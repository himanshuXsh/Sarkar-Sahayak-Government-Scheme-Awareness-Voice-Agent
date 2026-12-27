import pytest
from app.services.chunker import chunk_text, chunk_scheme


def test_chunk_size_overlap():
    words = ["w"] * 1000
    text = " ".join(words)
    chunks = chunk_text(text, size=100, overlap=10)
    assert len(chunks) > 1
    # each chunk ~100 words
    assert len(chunks[0].split()) == 100


def test_empty():
    assert chunk_text("") == []
    assert chunk_text("   ") == []


def test_chunk_scheme_sections():
    class S:
        slug = "x"
        description = "desc"
        eligibility_summary = "eligible farmers"
        benefits = "money"
        application_process = "apply online"
        documents_required = "aadhaar"
    cs = chunk_scheme(S())
    assert len(cs) >= 4
    sections = {c["metadata"]["section"] for c in cs}
    assert "eligibility" in sections
    assert "benefits" in sections
