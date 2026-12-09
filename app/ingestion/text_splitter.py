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


FRONT_MATTER_KEYS = {
    "title", "doc_id", "team", "date", "version", "status", "confidentiality"
}


def _read_front_matter(text: str, metadata: dict) -> str:
    """
    Read a leading "---" block of "key: value" lines into metadata and
    return the text without it. Documents without one are unchanged.
    """
    lines = text.lstrip("\ufeff").splitlines()

    if not lines or lines[0].strip() != "---":
        return text

    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            for line in lines[1:index]:
                key, _, value = line.partition(":")
                key = key.strip().lower()

                if key in FRONT_MATTER_KEYS and value.strip():
                    metadata[key] = value.strip()

            return "\n".join(lines[index + 1:])

    return text


def version_key(version: str) -> tuple:
    """Order versions like "1.0" < "2.0" < "10.1"; unknown sorts lowest."""
    parts = []

    for piece in str(version).split("."):
        digits = "".join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits) if digits else 0)

    return tuple(parts)


def parse_document(text: str) -> tuple[dict, list[dict]]:
    """
    Split a document into sections using markdown-style headings
    ("# Title", "## Section"). Metadata comes from a "---" front matter
    block, or from "Version: 2.1" / "Date: 2025-03-01" lines placed
    before the first heading.

    Returns (metadata, [{"title": str, "body": str}, ...]).
    """
    metadata = {"version": "unknown", "date": "unknown"}
    text = _read_front_matter(text, metadata)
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
