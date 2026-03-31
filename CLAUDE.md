# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Project Is

**Regatta** — Financial Audit SaaS. A multi-tenant web application that takes a PDF, runs OCR via Mistral API, then audits the extracted content with 3 parallel Gemini agents (maths, semantic, cross-slide). Produces an annotated PDF with highlighted anomalies.

## Project Structure

```
regatta/
├── poc/                    # Legacy POC (Streamlit) — kept for debug
│   ├── src/                # Streamlit app + agents + extractors
│   ├── tests/              # Unit tests for the audit engine
│   └── requirements.txt
├── backend/                # FastAPI + Celery + PostgreSQL
│   ├── app/
│   │   ├── main.py         # FastAPI entry point
│   │   ├── config.py       # pydantic-settings
│   │   ├── database.py     # SQLAlchemy engine + session
│   │   ├── celery_app.py   # Celery + Redis config
│   │   ├── models/         # SQLAlchemy ORM (5 tables)
│   │   ├── schemas/        # Pydantic request/response
│   │   ├── api/            # FastAPI routers (auth, documents, audits)
│   │   ├── services/       # Business logic (auth, storage)
│   │   ├── workers/        # Celery tasks (audit pipeline)
│   │   └── core/           # Audit engine (reused from POC)
│   │       ├── agents/     # MathsAuditor, SemanticAuditor, CrossChecker
│   │       ├── extractors/ # MistralOCRClient
│   │       ├── prompts/    # System + user prompts for each agent
│   │       ├── orchestrator.py
│   │       ├── pdf_annotator.py
│   │       └── utils.py
│   ├── alembic/            # DB migrations
│   └── tests/
├── frontend/               # Next.js 14 + TypeScript + Tailwind
│   └── src/
│       ├── app/            # Pages (login, dashboard, audit results)
│       ├── components/     # React components
│       ├── lib/            # API client, auth store, utils
│       └── hooks/
└── docker-compose.yml      # PG + Redis + MinIO + Backend + Worker + Frontend
```

## Commands

```bash
# ── Development (Docker) ──
docker compose up db redis minio -d       # Start infra services
docker compose up -d                       # Start everything

# ── Backend ──
cd backend
pip install -r requirements.txt            # Install Python deps
uvicorn app.main:app --reload --port 8000  # Start API (hot reload)
celery -A app.celery_app worker --loglevel=info --pool=solo  # Start worker

# ── Database ──
cd backend
alembic revision --autogenerate -m "description"  # Generate migration
alembic upgrade head                               # Apply migrations
alembic downgrade -1                               # Rollback last migration

# ── Frontend ──
cd frontend
npm install                                # Install Node deps
npm run dev                                # Start dev server (port 3000)

# ── Tests ──
cd backend
pytest                                     # All unit tests (mocked APIs)
pytest tests/core/                         # Core engine tests only

# ── Legacy POC (debug) ──
cd poc && streamlit run src/app.py         # Original Streamlit app
cd poc && pytest tests/ -v                 # POC engine tests
```

## Architecture

**Pipeline flow:** PDF upload → S3 storage → Celery task → Mistral OCR → 3 Gemini agents in parallel (ThreadPoolExecutor) → AuditReport → annotated PDF → S3 + PostgreSQL.

### Backend Layers

- **API** (`app/api/`): FastAPI routers. Auth (JWT), Documents (CRUD + upload), Audits (trigger + progress + results).
- **Services** (`app/services/`): Business logic. Auth (bcrypt + JWT), Storage (S3/MinIO via boto3).
- **Workers** (`app/workers/`): Celery tasks. `run_audit` is the main task that orchestrates the full pipeline.
- **Core** (`app/core/`): Audit engine reused from POC. Stateless agents, orchestrator with ThreadPoolExecutor, PDF annotator.

### Frontend Layers

- **Pages**: Login, Register, Dashboard (upload + document list), Audit results (progress → metrics → anomalies), Settings.
- **State**: TanStack Query for server state, Zustand for auth.
- **API Client**: Axios with JWT interceptor + auto-refresh.

### Database (PostgreSQL)

5 tables: `organizations`, `users`, `documents`, `audits` (with JSONB `report_json`), `anomalies` (denormalized for filtering).

### Async Processing

Audits run in Celery workers (Redis broker). The API returns 202 Accepted immediately. Frontend polls `/api/audits/{id}/progress` every 2s.

## API Keys

Required in `.env` (never committed):
- `MISTRAL_API_KEY` — for OCR extraction
- `GEMINI_API_KEY` — for all 3 audit agents
- `JWT_SECRET` — for JWT token signing (change in prod!)
- `DATABASE_URL` — PostgreSQL connection string
- `REDIS_URL` — Redis connection string
- `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_BUCKET` — S3/MinIO config

## Testing

Backend tests use `pytest` with mocked Gemini responses (see `tests/conftest.py`). The mock factory `build_gemini_response()` replicates Gemini's multi-part response structure.

API tests use `httpx.AsyncClient` with FastAPI's `TestClient`.

## Deployment

Docker-based deployment on Render:
- **Backend**: Docker web service (`backend/Dockerfile`)
- **Worker**: Same image, different start command (`celery worker`)
- **Frontend**: Static site or Docker
- **Database**: Render PostgreSQL (managed)
- **Redis**: Render Redis (managed)
- **Storage**: Cloudflare R2 (S3-compatible, free egress)

## Critical Rules

- **OCR:** Use Mistral API only. Never Tesseract or PyPDF2.
- **Math verification:** Agents must generate Python code that asserts sums — never calculate sums directly.
- **PDF images:** Use `pymupdf` (fitz) only for converting PDF pages to images.
- **Agents must be stateless:** Pure function or simple class taking `(context, data)` → `(analysis, flags)`.
- **Error handling:** If Mistral fails, flag the page as "UNREADABLE", do not hallucinate.
- **Tenant isolation:** Every DB query MUST filter by `organization_id`. Enforced in the service layer.
- **Files:** Never serve files directly. Always use presigned URLs with short TTL.
- **Core code:** `backend/app/core/` is the audit engine. Keep it independent from FastAPI/Celery — it should be importable and testable standalone.
