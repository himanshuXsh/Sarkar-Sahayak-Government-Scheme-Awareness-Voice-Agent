---
description: Run RAG pipeline evaluation (chunker unit tests + optional integration tests)
---

Run the RAG evaluation suite for the backend.

Steps:
1. `cd backend`
2. Run unit tests: `python -m pytest -q tests/test_chunker.py tests/test_embedder.py` (if present).
3. Run integration tests (requires Postgres+pgvector + Redis): `INTEGRATION=1 python -m pytest -q -k "search or ask"`.

If tests are missing, first scaffold them under `backend/tests/` covering:
- chunker: size/overlap, section detection, empty input.
- embedder: embedding dimension == 384.
- integration (gated): pgvector search returns relevant chunks, /ask returns answer with >=1 citation.
