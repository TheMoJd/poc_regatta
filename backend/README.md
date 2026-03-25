# Regatta — Backend API

FastAPI + Celery + PostgreSQL backend for the Regatta Financial Audit platform.

## Quick Start

```bash
# 1. Start infrastructure
docker compose up db redis minio -d

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run database migrations
alembic upgrade head

# 4. Start the API
uvicorn app.main:app --reload --port 8000

# 5. Start the Celery worker (separate terminal)
celery -A app.celery_app worker --loglevel=info --pool=solo
```

API docs available at `http://localhost:8000/docs` (Swagger UI).

## Project Structure

```
app/
├── main.py              # FastAPI app + routers
├── config.py            # Environment settings (pydantic-settings)
├── database.py          # SQLAlchemy engine + session
├── celery_app.py        # Celery instance (Redis broker)
├── models/              # SQLAlchemy ORM models
│   ├── organization.py  # Multi-tenant root
│   ├── user.py          # Users with JWT auth
│   ├── document.py      # Uploaded PDFs
│   ├── audit.py         # Audit runs with JSONB report
│   └── anomaly.py       # Denormalized anomalies
├── schemas/             # Pydantic request/response schemas
├── api/                 # FastAPI routers
│   ├── auth.py          # Register, login, refresh, me
│   ├── documents.py     # Upload, list, CRUD, start audit
│   ├── audits.py        # Progress, report, PDF, list
│   └── deps.py          # Auth dependencies (JWT decode)
├── services/            # Business logic
│   ├── auth_service.py  # Password hashing, JWT creation
│   └── storage_service.py  # S3/MinIO upload/download
├── workers/
│   └── audit_task.py    # Celery task: OCR → Agents → PDF → DB
└── core/                # Audit engine (from POC, unchanged)
    ├── agents/          # Gemini agents (maths, semantic, cross-slide)
    ├── extractors/      # Mistral OCR client
    ├── prompts/         # Agent prompt templates
    ├── orchestrator.py  # ThreadPoolExecutor parallel pipeline
    ├── pdf_annotator.py # PyMuPDF annotation
    └── utils.py         # Retry logic, table parsing
```

## Environment Variables

Create a `.env` file in the project root:

```env
DATABASE_URL=postgresql://regatta:regatta_dev@localhost:5432/regatta
REDIS_URL=redis://localhost:6379/0
S3_ENDPOINT=http://localhost:9000
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin
S3_BUCKET=regatta
JWT_SECRET=change-me-in-production
MISTRAL_API_KEY=your-key
GEMINI_API_KEY=your-key
```

## Database Migrations

```bash
# Generate a new migration after model changes
alembic revision --autogenerate -m "add column X to table Y"

# Apply all pending migrations
alembic upgrade head

# Rollback last migration
alembic downgrade -1
```

## API Endpoints

| Method | URL | Description |
|--------|-----|-------------|
| POST | `/api/auth/register` | Create account + organization |
| POST | `/api/auth/login` | Get JWT tokens |
| POST | `/api/auth/refresh` | Refresh access token |
| GET | `/api/auth/me` | Current user profile |
| POST | `/api/documents/upload` | Upload PDF |
| GET | `/api/documents` | List documents |
| GET | `/api/documents/{id}` | Document detail |
| DELETE | `/api/documents/{id}` | Soft-delete |
| GET | `/api/documents/{id}/download` | Presigned download URL |
| POST | `/api/documents/{id}/audit` | Start audit (async) |
| GET | `/api/audits/{id}/progress` | Poll audit progress |
| GET | `/api/audits/{id}/report` | Full audit report |
| GET | `/api/audits/{id}/pdf` | Annotated PDF URL |
| GET | `/api/audits/{id}` | Audit metadata |
| GET | `/api/audits` | List audits |
| GET | `/api/health` | Health check |
