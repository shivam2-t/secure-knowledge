from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth.api_key import generate_api_key, hash_api_key
from app.auth.models import ApiKey, AuditLog, Base
from app.mcp_server import server


def setup(monkeypatch, department="finance"):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)

    raw = generate_api_key()
    with Session() as db:
        db.add(ApiKey(name="t", key_hash=hash_api_key(raw),
                      department=department))
        db.commit()

    monkeypatch.setattr(server, "SessionLocal", Session)
    monkeypatch.setenv("SKA_API_KEY", raw)
    return Session


def test_missing_key_rejected(monkeypatch):
    setup(monkeypatch)
    monkeypatch.delenv("SKA_API_KEY")

    assert "error" in server.list_sources()


def test_restricted_and_missing_section_same_reply(monkeypatch):
    Session = setup(monkeypatch, "finance")
    seen = {}

    class Store:
        def get_section(self, source, section, allowed_departments):
            seen["allowed"] = allowed_departments
            return None

    monkeypatch.setattr(
        "app.retrieval.secure_retriever.get_vector_store", lambda: Store()
    )

    restricted = server.get_document_section("hr_salary.md", "Bands")
    missing = server.get_document_section("nope.md", "Nothing")

    assert restricted == missing == {"message": "Not found."}
    assert seen["allowed"] == ["finance", "employee"]

    with Session() as db:
        rows = db.query(AuditLog).all()
        assert {r.team for r in rows} == {"finance"}
        assert {r.outcome for r in rows} == {"not_found"}


def test_search_logs_without_content(monkeypatch):
    Session = setup(monkeypatch, "hr")

    class Store:
        def search_documents(self, query, allowed_departments, top_k):
            return [{
                "content": "SECRET SALARY TEXT",
                "metadata": {"source": "a.md", "section": "S",
                             "version": "1", "date": "2025"},
                "distance": 0.1
            }]

    monkeypatch.setattr(
        "app.retrieval.secure_retriever.get_vector_store", lambda: Store()
    )

    result = server.search_knowledge("salary bands")

    assert result["results"][0]["source"] == "a.md"

    with Session() as db:
        row = db.query(AuditLog).one()
        assert row.tool == "search_knowledge"
        assert "SECRET" not in row.query + row.outcome
