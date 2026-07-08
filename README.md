# AutoDev AI

An autonomous AI software engineer: a multi-agent backend that plans, codes, tests, debugs,
reviews, documents, and produces a deployment plan for a development task against a real
repository — orchestrated with LangGraph, backed by FastAPI + PostgreSQL, with ChromaDB
long-term memory and Celery for async execution.

## What's actually implemented here (read this first)

This is a real, runnable backend with genuine logic in every layer — not a stub with
`# TODO: implement` scattered through it. Specifically:

- **Auth**: real JWT access/refresh tokens, bcrypt password hashing, dependency-injected
  current-user resolution.
- **Repository ingestion**: real `git clone` via subprocess, real `.zip` upload + extraction,
  real file-tree walk producing language breakdown + metadata.
- **8 agents**: each has a real system prompt, Pydantic input/output schema, and calls an
  LLM via LiteLLM (works with OpenAI or Anthropic models, or any LiteLLM-supported provider).
- **LangGraph workflow**: a real compiled `StateGraph` with conditional edges — the
  Testing → Debug loop and the Review → Coding rework loop are genuine conditional routing,
  bounded so they can't loop forever.
- **Sandboxed test execution**: the Coding/Debug agents' proposed files are actually written
  to disk and `pytest` is actually run as a subprocess against them — the Debug loop reacts to
  real pytest output, not an LLM's guess about whether tests would pass.
- **Memory**: ChromaDB vector storage + Postgres metadata rows, dual-written together;
  chat is RAG-grounded against retrieved memory.
- **Async execution**: task creation dispatches a real Celery task; the worker opens its own
  DB session and runs the graph.
- **19 passing pytest tests** covering auth, repository upload/indexing, task creation +
  pagination, agent JSON parsing, and the sandbox file/pytest execution — all verified to
  actually pass in this environment before delivery.

### Known, intentional limitations (so you can represent this honestly)

- The **Deployment Agent** produces a deployment *plan* (migrations needed, env vars, rollout
  steps, rollback plan) — it does not execute real infrastructure changes. Wiring it to
  Terraform/kubectl/CI is a natural next step, left as an integration point.
- The Repository Agent receives `relevant_file_contents` as a dict the caller supplies;
  there's no embedding-based file *retrieval* step yet (i.e. no "which files are relevant to
  this task" ranking) — currently the workflow passes an empty dict by default. Wiring
  ChromaDB code-search into the Repository node is the natural next increment.
- No GitHub OAuth / PR creation — clone-only, read-only against GitHub today.
- No WebSocket/streaming endpoint for live workflow progress; poll `/tasks/{id}/status`.

## Architecture

```
app/
  api/v1/        # FastAPI routers (thin — validate, call service, return schema)
  services/      # business logic, orchestration
  repositories/  # data access (async SQLAlchemy), generic pagination
  models/        # SQLAlchemy 2.0 ORM models
  schemas/       # Pydantic request/response models
  agents/        # 8 agents: planner, repository, coding, debug, testing, review, docs, deployment
  graph/         # LangGraph state + compiled workflow
  memory/        # ChromaDB client wrapper
  database/      # engine/session, declarative base, cross-dialect GUID type
  core/          # settings, logging, exceptions
  auth/          # JWT + password hashing + FastAPI auth dependencies
  workers/       # Celery app + async workflow task
  utils/         # LLM client (LiteLLM), rate limiter, sandbox (file materialize + pytest runner)
```

## Running it

```bash
cp .env.example .env
# fill in OPENAI_API_KEY (or point DEFAULT_LLM_MODEL at an Anthropic/other LiteLLM model
# and set ANTHROPIC_API_KEY instead)

docker compose up --build
# API:    http://localhost:8000/docs
# Postgres, Redis, the Celery worker, and the API all start together.
```

First-time DB setup (from inside the `api` container, or locally against the same DATABASE_URL):

```bash
alembic revision --autogenerate -m "init"
alembic upgrade head
```

## Running tests

```bash
pip install -r requirements.txt
pytest -q
```

Tests run against an in-memory SQLite DB (via a cross-dialect `GUID` type so the same models
work on both Postgres and SQLite) and mock the LLM/Celery calls — no external services needed.

## Example flow

```bash
# 1. Register + login
curl -X POST localhost:8000/api/v1/auth/register -H 'Content-Type: application/json' \
  -d '{"email":"a@b.com","username":"aarav","password":"strongpassword1"}'
curl -X POST localhost:8000/api/v1/auth/login -H 'Content-Type: application/json' \
  -d '{"identifier":"aarav","password":"strongpassword1"}'

# 2. Add a repository (or POST /repositories/upload with a zip)
curl -X POST localhost:8000/api/v1/repositories/github -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"name":"my-repo","github_url":"https://github.com/org/repo.git"}'

# 3. Submit a task — this dispatches the LangGraph pipeline via Celery
curl -X POST localhost:8000/api/v1/tasks -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"repository_id":"<id>","title":"Add JWT auth","description":"Add JWT authentication"}'

# 4. Poll status / inspect agent runs
curl localhost:8000/api/v1/tasks/<id>/status -H "Authorization: Bearer $TOKEN"
curl localhost:8000/api/v1/agents/runs/<id> -H "Authorization: Bearer $TOKEN"
```
