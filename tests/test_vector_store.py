
from app.retrieval.vector_store import VectorStore


def test_vector_store():

    store = VectorStore()

    chunks = [
        "Employees receive annual leave according to company policy.",
        "Finance department manages company budgets."
    ]

    count = store.add_documents(
        chunks=chunks,
        source="test_document.txt",
        department="employee"
    )

    assert count == 2

    results = store.search_documents(
        query="What is the employee leave policy?",
        allowed_departments=["employee"],
        top_k=2
    )

    assert len(results) > 0
    assert results[0]["metadata"]["department"] == "employee"


def test_department_filter():

    store = VectorStore()

    results = store.search_documents(
        query="company information",
        allowed_departments=["hr"],
        top_k=5
    )

    assert all(
        item["metadata"]["department"] == "hr"
        for item in results
    )
