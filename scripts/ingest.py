"""
Usage: python -m scripts.ingest

Expects files in data/documents/<department>/ (.md, .txt, .pdf, .docx).
Use "# Section" headings plus optional "Version:" / "Date:" lines at top.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

from app.ingestion.document_loader import load_document
from app.ingestion.text_splitter import parse_document
from app.retrieval.vector_store import VALID_DEPARTMENTS, VectorStore

load_dotenv()

DOCUMENTS_PATH = Path(os.getenv("DOCUMENTS_PATH", "./data/documents"))


def main() -> None:
    store = VectorStore()

    for department_dir in sorted(DOCUMENTS_PATH.iterdir()):
        department = department_dir.name.lower()

        if not department_dir.is_dir() or department not in VALID_DEPARTMENTS:
            continue

        for file_path in sorted(department_dir.iterdir()):
            try:
                text = load_document(str(file_path))
            except ValueError:
                print(f"Skipped {file_path.name}: unsupported format")
                continue

            metadata, sections = parse_document(text)
            count = store.add_sections(
                sections=sections,
                source=file_path.name,
                department=department,
                version=metadata["version"],
                date=metadata["date"]
            )
            print(f"{department}/{file_path.name}: {count} chunks")


if __name__ == "__main__":
    main()
