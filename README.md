# RedLine AI

Automated review of financial slide decks. Upload a PDF (P&L, balance sheet, board deck) and get back a
report of calculation errors, text/figure inconsistencies and cross-page contradictions, with each anomaly
highlighted in an annotated copy of the PDF.

![CI](https://github.com/TheMoJd/poc_regatta/actions/workflows/ci.yml/badge.svg)

## How it works

```mermaid
flowchart LR
    UI[Next.js app] -- REST + JWT --> API[FastAPI]
    API -- PDF --> S3[(S3 / MinIO)]
    API -- metadata --> PG[(PostgreSQL)]
    API -- task --> Q[[Redis]] --> W[Celery worker]
    W -- PDF --> OCR[Mistral OCR]
    OCR -- Markdown per page --> W
    W --> A1[Maths agent<br/>Gemini 2.5 Pro + code execution]
    W --> A2[Semantic agent<br/>Gemini 2.5 Flash]
    W --> A3[Cross-slide agent<br/>Gemini 2.5 Pro]
    A1 & A2 & A3 --> R[Report JSON + annotated PDF]
    R --> PG & S3
```

1. The API stores the uploaded PDF in S3-compatible storage and answers `202 Accepted`.
2. A Celery worker sends the PDF to Mistral OCR and gets structured Markdown for every page.
3. Three Gemini agents run in parallel (thread pool):
   - **Maths**: writes and executes Python to recompute totals, subtotals and percentages in each table.
   - **Semantic**: checks that the commentary matches the figures, plus spelling.
   - **Cross-slide**: checks KPIs, labels and dates that appear on several pages.
4. Anomalies are stored in PostgreSQL, highlighted in a copy of the PDF with PyMuPDF, and the frontend
   polls the audit progress until the report is ready.

The app is multi-tenant: every user belongs to an organization and only sees its documents and audits.

## Stack

| Layer | Tools |
|---|---|
| Frontend | Next.js 14 (App Router), TypeScript, Tailwind CSS, TanStack Query, Zustand |
| API | FastAPI, SQLAlchemy 2, Alembic, Pydantic, JWT (access + refresh tokens) |
| Jobs | Celery + Redis |
| Storage | PostgreSQL 16, S3-compatible object storage (MinIO in dev, Cloudflare R2 in prod) |
| AI | Mistral OCR, Google Gemini 2.5 (Pro and Flash) through `google-genai` |
| Quality | pytest (124 tests, external APIs mocked), ruff, ESLint, GitHub Actions |
| Deployment | Docker Compose behind Caddy (VPS), or Render (`render.yaml`) |

## Getting started

Requirements: Docker with Compose, a [Mistral](https://console.mistral.ai) API key and a
[Gemini](https://aistudio.google.com/apikey) API key.

```bash
git clone https://github.com/TheMoJd/poc_regatta.git
cd poc_regatta
cp .env.example .env          # fill in MISTRAL_API_KEY and GEMINI_API_KEY
```

### Option A: everything in Docker

Uncomment the "Full Docker stack only" block in `.env` so the containers reach each other by service name,
then:

```bash
docker compose up --build
```

The backend container applies the Alembic migrations when it starts.

### Option B: infrastructure in Docker, code on the host (hot reload)

```bash
docker compose up db redis minio -d

# API (Python 3.11+)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Worker, in a second terminal
celery -A app.celery_app worker --loglevel=info --pool=solo

# Frontend, in a third terminal
cd frontend
cp .env.example .env.local
npm ci && npm run dev
```

| Service | URL |
|---|---|
| Web app | http://localhost:3000 |
| API docs (Swagger) | http://localhost:8000/docs |
| MinIO console | http://localhost:9001 (`minioadmin` / `minioadmin`) |
| Flower (Celery monitoring, option A) | http://localhost:5555 |

## Usage

1. Create an account on `/register` (this also creates your organization) and sign in.
2. Upload a PDF from the dashboard (50 MB max by default, `MAX_UPLOAD_SIZE_MB`).
3. Start an audit: the page shows its progress page by page.
4. Open the report to browse anomalies by page, category and severity, and download the annotated PDF.

Main endpoints: `POST /api/auth/register|login|refresh`, `POST /api/documents/upload`,
`POST /api/documents/{id}/audit`, `GET /api/audits/{id}/progress`, `GET /api/audits/{id}/report`,
`GET /api/audits/{id}/pdf`. The full list is in Swagger.

## Development

```bash
pip install ruff
ruff check . && ruff format --check .      # lint + formatting (config in ruff.toml)
cd backend && pytest -q                     # SQLite in memory, S3/Mistral/Gemini mocked
cd frontend && npm run lint && npm run build
```

Dependencies are pinned: edit `backend/requirements.in`, then regenerate `backend/requirements.txt`
(command at the top of the `.in` file).

## Deployment

`docker-compose.prod.yml` runs the API, worker, frontend, PostgreSQL and Redis behind an existing Caddy
reverse proxy (shared `web` network). Copy `.env.prod.example` to `.env.prod` and fill it in:

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

With `ENVIRONMENT=production` (set by the prod Compose file and `render.yaml`), the backend refuses to
start if `JWT_SECRET` is missing or left at its development default. Migrations run on container start
(`backend/entrypoint.sh`). `render.yaml` describes the same services for Render.

## Project layout

```text
backend/    FastAPI API, Celery worker, audit engine (app/core), Alembic migrations, tests
frontend/   Next.js web app
poc/        Original Streamlit prototype of the audit engine (see below)
```

`poc/` is the Streamlit prototype the audit engine was first built in. `backend/app/core` started as a copy
of it and is the maintained version; nothing in the app imports `poc/`. It is kept because it still holds
the agent-level unit tests and fixtures and a quick UI to debug one agent on one page
(`cd poc && pip install -r requirements.txt && streamlit run src/app.py`). It is frozen: it is not linted
or tested in CI, and 3 of its tests no longer match the agents' current output.

## Limitations

- Every audit calls paid APIs (Mistral OCR, then several Gemini calls per page); the cost grows with the
  number of pages.
- LLM agents can miss errors or flag false positives: the report is a review aid, not a certified audit.
- Tables are only as good as the OCR: scanned or image-heavy slides degrade the maths checks.
- Documents are sent to third-party APIs (Mistral, Google); do not upload data you are not allowed to share.
- No end-to-end browser tests; the frontend is covered by lint and type checking only.
- `backend/alembic/versions` contains an empty second `initial_schema` revision, kept because deployed
  databases already reference it.

## Context

RedLine AI started as a proof of concept (codename *Regatta*) for automating the proof-reading of
financial presentations, then grew into a multi-tenant web app. The repository contains no client
documents; bring your own PDFs to try it.

## License

[MIT](LICENSE)
