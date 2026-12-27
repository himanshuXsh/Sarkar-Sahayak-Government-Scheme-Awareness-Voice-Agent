# Phase 2 Spec — Backend DB + Auth

Status: Draft (Phase 2)
Owner: Sarkar Sahayak
Target: Populate the empty `backend/` placeholder with an async FastAPI service backed by
Postgres+pgvector and Redis, with JWT auth, scheme endpoints, caching, and pytest coverage.

## 1. Goals

- Decouple scheme data and user state from the Streamlit voice agent and the embedded
  system prompt.
- Provide a REST backend the Streamlit UI and (later) the LiveKit agent can call.
- Lay the groundwork for RAG: store scheme text as vector chunks in pgvector for
  semantic retrieval in Phase 3.
- Add user accounts, saved schemes, and eligibility-query history.

Non-goals (Phase 2): RAG retrieval endpoint, admin CMS, rate limiting, production deploy.

## 2. Directory layout

```
backend/
├── app/
│   ├── main.py                 # FastAPI app factory, lifespan, routers
│   ├── core/
│   │   ├── config.py           # pydantic-settings
│   │   ├── db.py               # async engine + session factory
│   │   ├── redis.py            # redis client factory
│   │   └── security.py         # JWT, password hashing, get_current_user
│   ├── models/                 # SQLAlchemy ORM models
│   │   ├── user.py
│   │   ├── scheme.py
│   │   ├── scheme_chunk.py
│   │   ├── saved_scheme.py
│   │   └── eligibility_history.py
│   ├── schemas/                # Pydantic request/response models
│   ├── api/v1/                 # route modules
│   │   ├── health.py
│   │   ├── auth.py
│   │   └── schemes.py
│   └── services/               # business logic (cache, scheme queries)
├── alembic/
│   ├── env.py                  # async migration env
│   └── versions/
├── tests/
│   ├── conftest.py
│   ├── test_health.py
│   ├── test_auth.py
│   ├── test_schemes.py
│   └── test_cache.py
├── Dockerfile
├── docker-compose.yml
├── alembic.ini
├── requirements.txt
└── .env.example
```

## 3. Docker Compose

Services:

- `postgres`: image `pgvector/pgvector:pg16`, env `POSTGRES_USER/DB/PASSWORD`, volume
  `pgdata`, healthcheck `pg_isready`.
- `redis`: image `redis:7-alpine`, healthcheck `redis-cli ping`.
- `api`: build from `Dockerfile`, depends_on postgres+redis (condition: service_healthy),
  env from `.env`, port `8000:8000`, command `uvicorn app.main:app --host 0.0.0.0 --port 8000`.

Volumes: `pgdata`, `redisdata`. Network: default bridge. Restart policy `unless-stopped`.

## 4. Configuration (pydantic-settings)

Env vars (all required unless noted):

- `DATABASE_URL` = `postgresql+asyncpg://user:pass@postgres:5432/sarkar_sahayak`
- `REDIS_URL` = `redis://redis:6379/0`
- `JWT_SECRET` (min 32 chars)
- `JWT_ALG` = `HS256`
- `ACCESS_TOKEN_EXPIRE_MINUTES` = `60`
- `CORS_ORIGINS` = `http://localhost:8501` (Streamlit) (optional, comma list)

Settings loaded once via `@lru_cache` `get_settings()`.

## 5. Database models (SQLAlchemy 2.0 async)

All models use `DeclarativeBase`, UUID primary keys (`uuid4`), `created_at`/`updated_at`
timestamps with `server_default=func.now()`.

### User
- `id` UUID PK
- `email` VARCHAR(255) UNIQUE NOT NULL
- `hashed_password` VARCHAR(255) NOT NULL
- `full_name` VARCHAR(255)
- `language_pref` VARCHAR(10) default `hi-IN`
- `is_active` BOOLEAN default true
- `created_at`, `updated_at`

### Scheme
- `id` UUID PK
- `slug` VARCHAR(100) UNIQUE NOT NULL (e.g. `pm-kisan`)
- `name` VARCHAR(255) NOT NULL
- `ministry` VARCHAR(255)
- `category` VARCHAR(50) NOT NULL (farmer/health/housing/education/employment/finance)
- `description` TEXT
- `eligibility_summary` TEXT
- `benefits` TEXT
- `application_process` TEXT
- `documents_required` TEXT (comma/newline list; JSONB in Phase 3)
- `official_url` VARCHAR(500)
- `is_active` BOOLEAN default true
- `created_at`, `updated_at`
- Indexes: `category`, `is_active`, `slug`.

### SchemeChunk (pgvector)
- `id` UUID PK
- `scheme_id` UUID FK schemes.id ON DELETE CASCADE
- `chunk_index` INT NOT NULL
- `content` TEXT NOT NULL
- `embedding` VECTOR(384)  (sentence-transformers all-MiniLM-L6-v2; revisit in Phase 3)
- `metadata` JSONB default `{}`
- `created_at`
- Index: HNSW on `embedding` with `vector_cosine_ops`.

### SavedScheme
- `id` UUID PK
- `user_id` UUID FK users.id ON DELETE CASCADE
- `scheme_id` UUID FK schemes.id ON DELETE CASCADE
- `saved_at` TIMESTAMPTZ default now
- Unique constraint `(user_id, scheme_id)`.

### EligibilityHistory
- `id` UUID PK
- `user_id` UUID FK users.id ON DELETE CASCADE
- `scheme_id` UUID FK schemes.id ON DELETE SET NULL (nullable)
- `query_text` TEXT NOT NULL
- `result` JSONB NOT NULL (eligibility outcome + matched schemes)
- `created_at`

## 6. Alembic (async)

- `alembic/env.py` uses `async_engine_from_config` and `run_sync` for DDL.
- First migration `0001_initial.py`: `CREATE EXTENSION IF NOT EXISTS vector`, create all tables,
  add HNSW index on `scheme_chunks.embedding`.
- Seed migration `0002_seed_schemes.py` (optional, data-only) inserts the 10 schemes from
  README/app.py. Marked `down_revision` of 0001.
- Commands: `alembic upgrade head`, `alembic revision --autogenerate -m "..."`.

## 7. Auth (JWT)

- Password hashing: bcrypt via `passlib[bcrypt]`.
- Token: `python-jose` HS256, payload `{sub: user_id, exp}`.
- Endpoints under `/api/v1/auth`:
  - `POST /register` body `{email, password, full_name?, language_pref?}` → 201 UserOut
  - `POST /login` (OAuth2PasswordRequestForm) → `{access_token, token_type: "bearer"}`
  - `GET /me` (auth required) → UserOut
- Dependency `get_current_user` decodes bearer token, loads User, raises 401 on invalid/expired.
- No refresh token in Phase 2 (short-lived 60 min access token).

## 8. Endpoints

### Health
- `GET /health` → `{status: "ok", db: bool, redis: bool}`. 503 if either down. No auth.

### Schemes (public read, auth for writes/saved)
- `GET /api/v1/schemes` query: `q` (search name/description ILIKE), `category`, `page`
  (default 1), `page_size` (default 20, max 100). Returns `{items, total, page, page_size}`.
  Redis cache key `schemes:list:{sha256(sorted query params)}`, TTL 300s.
- `GET /api/v1/schemes/{slug}` → SchemeOut. Cache key `schemes:detail:{slug}`, TTL 600s.
- `GET /api/v1/schemes/categories` → list of distinct categories.

### Saved schemes (auth required)
- `GET /api/v1/me/saved-schemes` → list of SavedSchemeOut (scheme embedded).
- `POST /api/v1/me/saved-schemes` body `{scheme_id}` → 201.
- `DELETE /api/v1/me/saved-schemes/{scheme_id}` → 204.

### Eligibility history (auth required)
- `GET /api/v1/me/eligibility-history` → paginated.
- `POST /api/v1/me/eligibility-history` body `{query_text, scheme_id?, result}` → 201.

Cache invalidation: any scheme write (admin, Phase 3) calls `invalidate_schemes_cache()` which
deletes keys matching `schemes:*`. Phase 2 ships read-only schemes, so invalidation is a
no-op hook but implemented.

## 9. Redis caching strategy

- Module `app/services/cache.py`: async helpers `get(key)`, `set(key, value, ttl)`,
  `delete(key)`, `delete_pattern(pattern)`.
- Serialization: `json.dumps`/`loads` with a custom encoder for UUID/datetime.
- Graceful degradation: if Redis unavailable, log warning and bypass cache (never fail a
  request because of cache).
- Cache-aside in route/service layer; TTLs per endpoint above.
- Tests mock Redis with `fakeredis` or a fake async client.

## 10. Pydantic schemas

- `UserCreate`, `UserOut` (no password), `Token`, `SchemeOut`, `SchemeListOut`,
  `SavedSchemeCreate`, `SavedSchemeOut`, `EligibilityHistoryCreate`, `EligibilityHistoryOut`,
  `HealthOut`. All use `model_config = ConfigDict(from_attributes=True)`.

## 11. Tests (pytest)

- `pytest-asyncio` with `asyncio_mode = "auto"`.
- Fixtures in `conftest.py`: async test DB (sqlite+aiosqlite for unit tests OR testcontainers
  postgres for integration; default to sqlite for speed, pgvector tests gated behind
  `INTEGRATION=1` env), async `AsyncClient` via `httpx`, auth token factory.
- Coverage targets: ≥80% on `app/api` and `app/services`.
- Test cases:
  - health: 200 with db+redis true (mocked), 503 when db down.
  - auth: register → login → /me; duplicate email 409; bad creds 401; expired token 401.
  - schemes: list pagination, filter by category, search q, detail by slug, 404 unknown slug.
  - cache: second identical request hits cache (assert redis get called / fewer DB queries),
    invalidation clears keys.
  - saved schemes + eligibility history: auth required (401 without token), CRUD happy path,
    unique constraint 409.

## 12. Dependencies (backend/requirements.txt)

```
fastapi>=0.115.0
uvicorn[standard]>=0.30.0
sqlalchemy[asyncio]>=2.0.30
asyncpg>=0.29.0
alembic>=1.13.0
pgvector>=0.3.0
redis>=5.0.0
pydantic-settings>=2.3.0
python-jose[cryptography]>=3.3.0
passlib[bcrypt]>=1.7.4
python-multipart>=0.0.9
httpx>=0.27.0
pytest>=8.0.0
pytest-asyncio>=0.23.0
aiosqlite>=0.20.0
fakeredis>=2.23.0
```

Root `requirements.txt` unchanged (voice agent). Optionally add a note in README.

## 13. Security notes

- Secrets only via env; never commit `.env`.
- CORS restricted to configured origins.
- Passwords never returned; bcrypt cost factor default (12).
- JWT secret rotation not handled in Phase 2 (document as future work).
- All DB access via parameterized SQLAlchemy queries (no raw SQL with user input except
  migrations).
- Input validation at schema boundary; pagination caps enforced.

## 14. Rollout order

1. 2a — Infra: Dockerfile, docker-compose, config, db/redis clients, `/health`.
2. 2b — Models + Alembic initial + seed migration.
3. 2c — Auth endpoints + JWT.
4. 2d — Schemes endpoints + Redis cache + saved/eligibility endpoints.
5. 2e — pytest suite + coverage gate.

## 15. Open questions

- Embedding dimension: 384 (MiniLM) vs 1536 (OpenAI). Decide before Phase 3 RAG; column
  is easy to migrate now but costlier later. Default 384 for self-hosted.
- Should `/schemes` be public or require auth? Proposed public (read-only) to keep Streamlit
  simple; saved/history require auth.
- Test DB strategy: sqlite for unit speed vs testcontainers for fidelity. Default sqlite,
  integration tests opt-in via `INTEGRATION=1`.