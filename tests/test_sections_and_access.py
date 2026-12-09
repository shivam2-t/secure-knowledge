from types import SimpleNamespace

from app.ingestion.text_splitter import parse_document
from app.retrieval.vector_store import VectorStore


SAMPLE = """Version: 2.1
Date: 2025-03-01

# Leave Policy

## Annual Leave
Employees receive twenty four days of annual leave.

## Sick Leave
Sick leave requires a medical certificate after three days.
"""


def test_parse_document_sections_and_metadata():
    metadata, sections = parse_document(SAMPLE)

    assert metadata == {"version": "2.1", "date": "2025-03-01"}
    assert [s["title"] for s in sections] == ["Annual Leave", "Sick Leave"]


def test_restricted_and_missing_sections_look_identical():
    store = VectorStore()
    _, sections = parse_document(SAMPLE)

    store.add_sections(
        sections, source="zz_test_hr_policy.md",
        department="hr", version="2.1", date="2025-03-01"
    )

    visible = store.get_section(
        "zz_test_hr_policy.md", "Annual Leave", ["hr", "employee"]
    )
    assert visible["metadata"]["version"] == "2.1"
    assert "twenty four" in visible["content"]

    restricted = store.get_section(
        "zz_test_hr_policy.md", "Annual Leave", ["finance", "employee"]
    )
    missing = store.get_section(
        "zz_test_missing.md", "Nothing", ["finance", "employee"]
    )
    assert restricted is None
    assert missing is None


def test_list_sources_hides_restricted_documents():
    store = VectorStore()
    _, sections = parse_document(SAMPLE)
    store.add_sections(
        sections, source="zz_test_hr_policy.md", department="hr"
    )

    finance_view = [
        s["source"] for s in store.list_sources(["finance", "employee"])
    ]
    hr_view = [s["source"] for s in store.list_sources(["hr", "employee"])]

    assert "zz_test_hr_policy.md" not in finance_view
    assert "zz_test_hr_policy.md" in hr_view


def test_search_never_returns_other_team_content():
    store = VectorStore()
    _, sections = parse_document(SAMPLE)
    store.add_sections(
        sections, source="zz_test_hr_policy.md", department="hr"
    )

    results = store.search_documents(
        "annual leave days", ["finance", "employee"], top_k=5
    )

    assert all(
        r["metadata"]["department"] in {"finance", "employee"}
        for r in results
    )
