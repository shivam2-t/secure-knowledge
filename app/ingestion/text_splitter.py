import re

HEADING_PATTERN = re.compile(r"^#{1,6}\s+(.+?)\s*$")
METADATA_PATTERN = re.compile(r"^(version|date)\s*:\s*(.+?)\s*$", re.IGNORECASE)


def split_text(
    text: str,
    chunk_size: int = 500,
    overlap: int = 50
) -> list[str]:

    if chunk_size <= 0 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("Invalid chunk size or overlap")

    words = text.split()
    chunks = []

    for start in range(0, len(words), chunk_size - overlap):
        chunk = words[start:start + chunk_size]

        if chunk:
            chunks.append(" ".join(chunk))

    return chunks


def parse_document(text: str) -> tuple[dict, list[dict]]:
    """
    Split a document into sections using markdown-style headings
    ("# Title", "## Section"). Lines such as "Version: 2.1" and
    "Date: 2025-03-01" before the first heading become metadata.

    Returns (metadata, [{"title": str, "body": str}, ...]).
    """
    metadata = {"version": "unknown", "date": "unknown"}
    sections = []
    current_title = "Introduction"
    current_lines = []

    def flush():
        body = "\n".join(current_lines).strip()
        if body:
            sections.append({"title": current_title, "body": body})

    for line in text.splitlines():
        heading = HEADING_PATTERN.match(line)

        if heading:
            flush()
            current_title = heading.group(1)
            current_lines = []
            continue

        meta = METADATA_PATTERN.match(line)

        if meta and not sections and not current_lines:
            metadata[meta.group(1).lower()] = meta.group(2)
            continue

        current_lines.append(line)

    flush()

    return metadata, sections
