# Phase 3 Spec — RAG Pipeline over pgvector

Status: Draft (Phase 3)
Depends on: Phase 2 (backend DB + auth, Scheme/SchemeChunk models)

## 1. Goals

- Move scheme knowledge out of the embedded system prompt into a retrievable corpus.
- Enable semantic search over scheme chunks via pgvector.
- Expose a `/search` (or `/ask`) endpoint the Streamlit UI and LiveKit agent can call.
- Keep answers grounded in retrieved chunks (cite source scheme).

Non-goals (Phase 3): full chat memory, agent tool-calling, multilingual embedding fine-tuning.

## 2. Pipeline overview

```
Ingest (offline/CLI)
  scheme markdown/json -> chunker -> embedder (MiniLM 384d) -> SchemeChunk rows

Query (online)
  user query -> embed -> pgvector cosine search (top-k) -> rerank (optional)
  -> build context -> Groq LLM -> answer with citations
```

## 3. Chunking

- Input: `Scheme` rows (seeded) + optional long-form scheme docs in `backend/data/schemes/*.md`.
- Chunk size: ~400 tokens, overlap 50 tokens. One chunk per logical section
  (eligibility, benefits, application process, documents) preferred; fallback to
  sliding window.
- Each chunk stores `scheme_id`, `chunk_index`, `content`, `metadata` (section name).
- Idempotent ingest: upsert by (scheme_id, chunk_index); delete stale chunks.

## 4. Embeddings

- Model: `sentence-transformers/all-MiniLM-L6-v2` (384 dim) — matches `VECTOR(384)`.
- Run locally in backend process (no external embedding API in Phase 3).
- Batch embedding during ingest; single-query embedding at request time.
- Cache query embeddings in Redis (TTL 1h) keyed by normalized query hash.

## 5. Retrieval

- `POST /api/v1/search` body `{query, top_k=5, category?}` (public).
- Embed query -> `SELECT ... ORDER BY embedding <=> :q LIMIT top_k` (cosine).
- Optional category filter on joined Scheme.
- Return `{results: [{scheme_slug, scheme_name, chunk, score}]}`.

- `POST /api/v1/ask` body `{query, language?}` (public or auth):
  - retrieve top-k chunks
  - build prompt: system (scheme assistant persona) + context block with citations
  - Groq LLM `openai/gpt-oss-20b`, max ~3 sentences, Roman script
  - return `{answer, citations: [{scheme_slug, chunk_index}], language}`.

## 6. Ingestion CLI

- `backend/scripts/ingest.py`:
  - `--source db` (re-chunk existing schemes) or `--source dir` (markdown files).
  - `--reset` to wipe chunks first.
  - Logs progress; idempotent.

## 7. Caching

- Search results cached in Redis by query hash (TTL 300s).
- Ask results NOT cached (LLM non-determinism + personalization later).

## 8. Tests

- Unit: chunker (size/overlap, section detection), embedding dim assertion.
- Integration (gated `INTEGRATION=1`): pgvector search returns relevant chunks,
  `/ask` returns answer with at least one citation.
- Mock Groq in unit tests; real call only in integration.

## 9. Dependencies (add to backend/requirements.txt)

```
sentence-transformers>=2.7.0
numpy>=1.26.0
```

## 10. Rollout

1. 3a — Chunker + ingest CLI for existing schemes.
2. 3b — Embedding + pgvector upsert.
3. 3c — `/search` endpoint + cache.
4. 3d — `/ask` endpoint with Groq + citations.
5. 3e — Wire Streamlit + voice agent to `/ask` (optional, may stay Phase 4).

## 11. Open questions

- Whether to keep the embedded system prompt as fallback when retrieval returns
  low-confidence results (score threshold). Proposed: yes, fallback to prompt knowledge.
- Multilingual queries: MiniLM is English-centric; consider `paraphrase-multilingual-MiniLM-L12-v2`
  (384 dim, same column) for Hindi queries. Decide in 3a.