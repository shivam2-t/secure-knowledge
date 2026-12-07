
from pathlib import Path
from pypdf import PdfReader
from docx import Document


def load_document(file_path: str) -> str:
    path = Path(file_path)
    extension = path.suffix.lower()

    if extension == ".pdf":
        reader = PdfReader(str(path))
        return "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

    elif extension in {".txt", ".md"}:
        return path.read_text(encoding="utf-8")

    elif extension == ".docx":
        document = Document(str(path))
        return "\n".join(
            paragraph.text
            for paragraph in document.paragraphs
        )

    else:
        raise ValueError(
            f"Unsupported file format: {extension}"
        )
