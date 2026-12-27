# Phase 4 Spec — Multi-Agent LangGraph Workflow

Status: Draft (Phase 4)
Depends on: Phase 3 (RAG retriever `/search`, `/ask`, Scheme/SchemeChunk models)

## 1. Goals

- Replace the single-prompt answer path with a LangGraph state machine that routes a user
  query to specialized agents.
- Keep scheme answers grounded in Phase 3 RAG retrieval (citations required).
- Add deterministic eligibility evaluation (Python rules) + LLM explanation.
- Add structured document-guidance checklists.
- Enforce multilingual output + source citations via a validator node.

Non-goals (Phase 4): voice-agent wiring, persistent chat memory, streaming, admin UI.

## 2. Graph overview

```
START
  -> supervisor (intent router)
  -> conditional:
       scheme_search     -> scheme_research (RAG retriever) -> explainer -> validator -> END
       eligibility_check -> scheme_research -> eligibility_rules (Python) -> explainer -> validator -> END
       document_guidance -> scheme_research -> document_guidance (Pydantic checklist) -> explainer -> validator -> END
       general          -> explainer (no retrieval) -> validator -> END
```

All nodes share a single `AgentState` TypedDict. LLM calls go through Groq
`openai/gpt-oss-20b` (same model as Phase 3). Retrieval reuses `app.services.search.search`.

## 3. State

`backend/app/agents/state.py`:

```python
class AgentState(TypedDict, total=False):
    query: str
    language: str | None          # requested output language (e.g. "hi")
    intent: str                   # scheme_search | eligibility_check | document_guidance | general
    profile: dict                 # optional user profile for eligibility
    retrieved: list[dict]          # search results
    eligibility: dict             # {eligible: bool, matched_rules, missing}
    documents: list[dict]         # checklist items
    answer: str
    citations: list[dict]         # [{scheme_slug, chunk_index}]
    validation: dict              # {ok: bool, issues: list[str]}
    error: str | None
```

## 4. Nodes

### 4.1 Supervisor (`supervisor.py`)
- Input: `query`.
- LLM classifies intent into one of 4 labels (structured output via Pydantic).
- Fallback: keyword heuristics if LLM fails (eligibility keywords, document keywords).
- Writes `intent`.

### 4.2 Scheme Research Agent (`scheme_research.py`)
- Calls `search(db, query, top_k=5)` (Phase 3 retriever).
- Writes `retrieved` (list of results with scheme_slug, scheme_name, chunk, chunk_index).
- If empty, sets `error="no_results"`.

### 4.3 Eligibility Rule Engine (`eligibility.py`)
- Pure Python, deterministic. No LLM.
- Input: `profile` + retrieved schemes' eligibility text.
- Rules: age range, income ceiling, gender, category (farmer/health/etc.), state.
- Output: `{eligible: bool, matched: list[str], missing: list[str], scheme_slug}`.
- LLM Explainer: turns rules outcome + retrieved context into ≤3 sentence Roman-script answer.

### 4.4 Document Guidance Agent (`document_guidance.py`)
- Pydantic model `DocumentChecklist` with items `{name, required: bool, notes}`.
- LLM produces structured checklist from retrieved scheme's documents_required + application_process.
- Validated with Pydantic; retry once on parse failure.

### 4.5 LLM Explainer (shared, `explainer.py`)
- Builds prompt from intent + retrieved context + eligibility/documents.
- Groq call, max 256 tokens, Roman script, ≤3 sentences, cite scheme slugs.
- Writes `answer`, `citations`.

### 4.6 Multilingual Validator (`validator.py`)
- Checks:
  1. Answer language matches requested `language` (script/heuristic; for "hi" ensure Devanagari or Roman-Hindi acceptable per project convention — Roman script mandated by voice agent, so validator checks Roman-only + no script mixing).
  2. At least one citation present when retrieved non-empty.
  3. Answer length ≤3 sentences.
- On failure: append issue to `validation.issues`, set `validation.ok=False`. Optionally re-run explainer once with corrective instruction.

## 5. Directory layout

```
backend/app/agents/
├── __init__.py
├── state.py
├── prompts.py
├── supervisor.py
├── scheme_research.py
├── eligibility.py
├── document_guidance.py
├── explainer.py
├── validator.py
└── graph.py            # build_graph() returns compiled StateGraph
backend/app/api/v1/agent.py   # POST /api/v1/agent  {query, language?, profile?}
```

## 6. API

`POST /api/v1/agent`
- Body: `{query, language?, profile?: {age, income, gender, category, state}}`
- Response: `{answer, intent, citations, eligibility?, documents?, validation}`
- Auth: public (matches /ask). Rate limiting deferred.

## 7. Dependencies (add to backend/requirements.txt)

```
langgraph>=0.2.0
langchain-core>=0.3.0
langchain-groq>=0.2.0
```

(langchain-groq already transitively available; pin explicitly.)

## 8. Tests

- `tests/test_eligibility.py`: rule engine unit tests (age/income/gender boundaries).
- `tests/test_validator.py`: language/citation/sentence-count checks.
- `tests/test_graph.py`: smoke test with mocked search + mocked Groq, assert intent routing
  and non-empty answer + citations.
- Mock LLM and retriever; no network in unit tests.

## 9. Rollout

1. 4a — State + graph skeleton + supervisor (mocked).
2. 4b — Scheme research node wired to Phase 3 search.
3. 4c — Eligibility rules + explainer.
4. 4d — Document guidance structured output.
5. 4e — Validator + retry.
6. 4f — API endpoint + tests.

## 10. Open questions

- Whether eligibility rules should be data-driven (JSON rules per scheme) vs hardcoded Python.
  Proposed: start with Python functions per category, migrate to JSON rules in Phase 5.
- Whether validator failure should block response or just flag. Proposed: flag only, return answer.
- Concurrency: LangGraph sync vs async nodes. Proposed: async nodes (search/db are async).
