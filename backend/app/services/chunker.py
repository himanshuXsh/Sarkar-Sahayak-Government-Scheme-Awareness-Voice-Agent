"""Chunking helpers for scheme text."""
import re


SECTION_NAMES = ["eligibility", "benefits", "application", "documents", "overview"]


def detect_section(text: str) -> str:
    low = text.lower()
    for name in SECTION_NAMES:
        if name in low:
            return name
    return "overview"


def chunk_text(text: str, size: int = 400, overlap: int = 50) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks = []
    step = max(1, size - overlap)
    i = 0
    while i < len(words):
        chunk = " ".join(words[i:i + size])
        if chunk.strip():
            chunks.append(chunk)
        i += step
        if i >= len(words):
            break
    return chunks


def chunk_scheme(scheme) -> list[dict]:
    """Return list of {chunk_index, content, metadata} for a scheme row."""
    sections = []
    for field, name in [
        ("eligibility_summary", "eligibility"),
        ("benefits", "benefits"),
        ("application_process", "application"),
        ("documents_required", "documents"),
        ("description", "overview"),
    ]:
        val = getattr(scheme, field, None)
        if val:
            sections.append((name, val))
    out = []
    idx = 0
    for name, val in sections:
        for c in chunk_text(val, 400, 50):
            out.append({"chunk_index": idx, "content": c, "metadata": {"section": name}})
            idx += 1
    if not out:
        for c in chunk_text(scheme.description or "", 400, 50):
            out.append({"chunk_index": idx, "content": c, "metadata": {"section": "overview"}})
            idx += 1
    return out
