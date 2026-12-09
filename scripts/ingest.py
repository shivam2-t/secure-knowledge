"""
Usage: python -m scripts.ingest

Expects files in data/documents/<team>/ (.md, .txt, .pdf, .docx) where
<team> is employee, hr or finance. Use "# Title" / "## Section" headings
and either a "---" front matter block (title, doc_id, team, date, version,
status) or "Version:" / "Date:" lines at the top.

When several files share a doc_id, only the highest version is indexed;
older versions are removed from the index so they are never searchable.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

from app.ingestion.document_loader import load_document
from app.ingestion.text_splitter import parse_document, version_key
from app.retrieval.vector_store import VALID_DEPARTMENTS, VectorStore

load_dotenv()

DOCUMENTS_PATH = Path(os.getenv("DOCUMENTS_PATH", "./data/documents"))

# A document tagged "all" is visible to every key, which is the employee team.
TEAM_ALIASES = {"all": "employee"}


def _load_all(root: Path) -> list[dict]:
    documents = []

    for team_dir in sorted(root.iterdir()):
        folder_team = team_dir.name.lower()

        if not team_dir.is_dir() or folder_team not in VALID_DEPARTMENTS:
            continue

        for file_path in sorted(team_dir.iterdir()):
            try:
                text = load_document(str(file_path))
            except ValueError:
                print(f"Skipped {file_path.name}: unsupported format")
                continue

            metadata, sections = parse_document(text)
            team = metadata.get("team", folder_team).lower()
            team = TEAM_ALIASES.get(team, team)

            if team not in VALID_DEPARTMENTS or team != folder_team:
                print(f"Skipped {file_path.name}: team '{team}' does not "
                      f"match folder '{folder_team}'")
                continue

            documents.append({
                "source": file_path.name,
                "team": team,
                "metadata": metadata,
                "sections": sections,
            })

    return documents


def ingest_directory(store: VectorStore, root: Path) -> None:
    documents = _load_all(root)

    latest = {}
    for doc in documents:
        doc_id = doc["metadata"].get("doc_id")

        if doc_id is None:
            continue

        key = version_key(doc["metadata"]["version"])
        if doc_id not in latest or key > latest[doc_id][0]:
            latest[doc_id] = (key, doc["source"])

    for doc in documents:
        metadata = doc["metadata"]
        doc_id = metadata.get("doc_id")

        if doc_id is not None and latest[doc_id][1] != doc["source"]:
            store.delete_source(doc["source"])
            print(f"{doc['team']}/{doc['source']}: superseded, not indexed")
            continue

        count = store.add_sections(
            sections=doc["sections"],
            source=doc["source"],
            department=doc["team"],
            version=metadata["version"],
            date=metadata["date"],
            doc_id=doc_id,
            status=metadata.get("status")
        )
        print(f"{doc['team']}/{doc['source']}: {count} chunks")


def main() -> None:
    ingest_directory(VectorStore(), DOCUMENTS_PATH)


if __name__ == "__main__":
    main()
