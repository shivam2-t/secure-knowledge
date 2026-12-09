
import pytest
from types import SimpleNamespace

from app.retrieval.secure_retriever import (
    get_allowed_departments,
    secure_search
)


def test_hr_department_permissions():
    user = SimpleNamespace(department="hr")

    assert get_allowed_departments(user) == ["hr", "employee"]


def test_finance_department_permissions():
    user = SimpleNamespace(department="finance")

    assert get_allowed_departments(user) == ["finance", "employee"]


def test_employee_department_permissions():
    user = SimpleNamespace(department="employee")

    assert get_allowed_departments(user) == ["employee"]


def test_removed_departments_rejected():
    for removed in ("general", "engineering"):
        user = SimpleNamespace(department=removed)

        with pytest.raises(PermissionError):
            get_allowed_departments(user)


def test_invalid_department_rejected():
    user = SimpleNamespace(department="marketing")

    with pytest.raises(PermissionError):
        get_allowed_departments(user)


def test_missing_department_rejected():
    user = SimpleNamespace(department=None)

    with pytest.raises(PermissionError):
        get_allowed_departments(user)


def test_secure_search_uses_department_filter(monkeypatch):

    user = SimpleNamespace(
        username="test_hr",
        department="hr"
    )

    class MockVectorStore:

        def search_documents(
            self,
            query,
            allowed_departments,
            top_k
        ):
            assert allowed_departments == ["hr", "employee"]
            assert top_k == 5

            return [
                {
                    "content": "HR leave policy",
                    "metadata": {"department": "hr"},
                    "distance": 0.2
                }
            ]

    monkeypatch.setattr(
        "app.retrieval.secure_retriever.get_vector_store",
        lambda: MockVectorStore()
    )

    results = secure_search(
        query="What is the leave policy?",
        user=user
    )

    assert len(results) == 1
    assert results[0]["metadata"]["department"] == "hr"


def test_empty_query_rejected():

    user = SimpleNamespace(department="hr")

    with pytest.raises(ValueError):
        secure_search("", user)


def test_invalid_top_k_rejected():

    user = SimpleNamespace(department="hr")

    with pytest.raises(ValueError):
        secure_search("leave policy", user, top_k=100)
