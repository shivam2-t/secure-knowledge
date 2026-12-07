from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent.graph import REFUSAL_MESSAGE, run_agent
from app.api.ask import ask_router
from app.auth.api_key import generate_api_key, hash_api_key
from app.auth.models import ApiKey, AuditLog, Base
from app.database import get_db


class FakeLLM:
    """Scripted replies keyed on the prompt's first words."""

    def __init__(self, grade="YES", answer="Twenty four days [1]."):
        self.grade, self.answer, self.prompts = grade, answer, []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        if prompt.startswith("You route"):
            reply = "SEARCH" if "leave" in prompt else "REFUSE"
        elif prompt.startswith("Do the passages"):
            reply = self.grade
        elif prompt.startswith("Rewrite"):
            reply = "annual leave days"
        else:
            reply = self.answer
        return SimpleNamespace(content=reply)


CHUNK = [{
    "content": "Employees receive twenty four days of leave.",
    "metadata": {
        "source": "hr_policy.md", "section": "Annual Leave",
        "version": "2.1", "date": "2025-03-01", "department": "hr"
    }
}]


def test_answer_has_citation():
    result = run_agent("leave days?", lambda q: CHUNK, FakeLLM())

    assert result["outcome"] == "answered"
    assert result["citations"] == [{
        "source": "hr_policy.md", "section": "Annual Leave",
        "version": "2.1", "date": "2025-03-01"
    }]


def test_unrelated_question_refused_without_search():
    calls = []
    result = run_agent(
        "tell me a joke", lambda q: calls.append(q) or CHUNK, FakeLLM()
    )

    assert result["answer"] == REFUSAL_MESSAGE
    assert calls == []


def test_rewrites_once_then_refuses():
    queries = []
    result = run_agent(
        "leave?", lambda q: queries.append(q) or CHUNK, FakeLLM(grade="NO")
    )

    assert result["outcome"] == "refused"
    assert queries == ["leave?", "annual leave days"]


def test_no_results_refuses():
    result = run_agent("leave days?", lambda q: [], FakeLLM())

    assert result["answer"] == REFUSAL_MESSAGE
    assert result["citations"] == []


def test_answer_without_citation_is_refused():
    result = run_agent(
        "leave days?", lambda q: CHUNK, FakeLLM(answer="Twenty four days.")
    )

    assert result["outcome"] == "refused"


def test_ask_endpoint_uses_key_team_and_audits(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)

    raw = generate_api_key()
    with Session() as db:
        db.add(ApiKey(name="f", key_hash=hash_api_key(raw),
                      department="finance"))
        db.commit()

    seen = {}

    def fake_search(query, user, top_k):
        seen["department"] = user.department
        return []

    monkeypatch.setattr("app.api.ask.secure_search", fake_search)
    monkeypatch.setattr(
        "app.agent.graph.get_default_llm", lambda: FakeLLM()
    )

    app = FastAPI()
    app.include_router(ask_router)

    def override_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    body = {"question": "How many leave days do I get?"}

    assert client.post("/ask", json=body).status_code == 401

    response = client.post("/ask", json=body, headers={"X-API-Key": raw})

    assert response.status_code == 200
    assert response.json()["answer"] == REFUSAL_MESSAGE
    assert seen["department"] == "finance"

    with Session() as db:
        row = db.query(AuditLog).one()
        assert (row.team, row.tool, row.outcome) == (
            "finance", "ask", "refused"
        )
        assert raw not in row.query
