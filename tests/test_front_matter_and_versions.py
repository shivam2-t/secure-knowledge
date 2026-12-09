from app.ingestion.text_splitter import parse_document, version_key
from app.retrieval.vector_store import VectorStore
from scripts.ingest import ingest_directory

V1 = """---
title: Leave Policy
doc_id: zz-hr-leave
team: hr
date: 2024-02-01
version: 1.0
status: superseded by version 2.0
---

# Leave Policy

## Annual Leave
Full-time employees receive 20 days of paid annual leave.
"""

V2 = """---
title: Leave Policy
doc_id: zz-hr-leave
team: hr
date: 2026-01-15
version: 2.0
status: current
---

# Leave Policy

## Annual Leave
Full-time employees receive 24 days of paid annual leave.
"""


def test_front_matter_is_parsed_and_not_part_of_sections():
    metadata, sections = parse_document(V2)

    assert metadata["doc_id"] == "zz-hr-leave"
    assert metadata["team"] == "hr"
    assert metadata["version"] == "2.0"
    assert metadata["date"] == "2026-01-15"
    assert [s["title"] for s in sections] == ["Annual Leave"]
    assert "doc_id" not in sections[0]["body"]


def test_version_ordering():
    assert version_key("2.0") > version_key("1.0")
    assert version_key("10.1") > version_key("9.9")
    assert version_key("unknown") < version_key("0.1")


def test_only_latest_version_is_searchable(tmp_path):
    hr_dir = tmp_path / "hr"
    hr_dir.mkdir()
    (hr_dir / "zz_leave_v1.md").write_text(V1, encoding="utf-8")
    (hr_dir / "zz_leave_v2.md").write_text(V2, encoding="utf-8")

    store = VectorStore()
    ingest_directory(store, tmp_path)

    old = store.get_section("zz_leave_v1.md", "Annual Leave", ["hr"])
    new = store.get_section("zz_leave_v2.md", "Annual Leave", ["hr"])

    assert old is None
    assert "24 days" in new["content"]
    assert new["metadata"]["doc_id"] == "zz-hr-leave"

    results = store.search_documents(
        "how many days of annual leave", ["hr"], top_k=5
    )
    assert not any(
        r["metadata"]["source"] == "zz_leave_v1.md" for r in results
    )


def test_team_must_match_folder(tmp_path, capsys):
    folder = tmp_path / "finance"
    folder.mkdir()
    (folder / "zz_wrong_team.md").write_text(V2, encoding="utf-8")

    store = VectorStore()
    ingest_directory(store, tmp_path)

    assert store.get_section(
        "zz_wrong_team.md", "Annual Leave", ["hr", "finance"]
    ) is None
    assert "does not match folder" in capsys.readouterr().out
