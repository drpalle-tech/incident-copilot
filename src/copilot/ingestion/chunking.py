"""Structure-aware chunking: one chunk per markdown section, split further only if too long."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Document:
    name: str  # path relative to the knowledge root, e.g. runbooks/RB-001-x.md
    text: str


def split_long(text: str, max_chars: int) -> list[str]:
    parts: list[str] = []
    current = ""
    for paragraph in text.split("\n\n"):
        if current and len(current) + len(paragraph) + 2 > max_chars:
            parts.append(current)
            current = paragraph
        else:
            current = f"{current}\n\n{paragraph}" if current else paragraph
    return [*parts, current] if current else parts


def chunk_document(doc: Document, max_chars: int = 1500) -> list[dict]:
    folder, filename = doc.name.split("/", 1)
    source = {"runbooks": "runbook", "incidents": "incident"}[folder]
    doc_id = re.match(r"[A-Z]+-\d+", filename).group(0)

    title_match = re.search(r"^# (.+)$", doc.text, re.MULTILINE)
    title = title_match.group(1).strip() if title_match else doc_id

    chunks = []
    for block in re.split(r"^## ", doc.text, flags=re.MULTILINE)[1:]:
        section, _, body = block.partition("\n")
        for piece in split_long(body.strip(), max_chars):
            chunks.append(
                {
                    "id": f"{doc_id}#{len(chunks) + 1}",
                    "source": source,
                    "title": title,
                    "section": section.strip(),
                    "content": piece,
                }
            )
    return chunks
