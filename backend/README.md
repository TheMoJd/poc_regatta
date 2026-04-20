# Redline AI — Backend API

FastAPI + Celery + PostgreSQL. Moteur d'audit financier multi-tenant.

## Quick Start (dev local)

```bash
# 1. Infrastructure
docker compose up db redis minio -d          # depuis la racine

# 2. Dépendances Python
pip install -r requirements.txt

# 3. Migrations BDD
alembic upgrade head

# 4. API (terminal 1)
uvicorn app.main:app --reload --port 8000

# 5. Worker Celery (terminal 2)
celery -A app.celery_app worker --loglevel=info --pool=solo
```

API docs : `http://localhost:8000/docs` (Swagger UI).

## Structure

```
app/
├── main.py                      # FastAPI app + CORS + routers
├── config.py                    # pydantic-settings (env vars)
├── database.py                  # SQLAlchemy engine + session
├── celery_app.py                # Celery instance (Redis broker)
├── models/                      # SQLAlchemy ORM
│   ├── organization.py          # Tenant racine
│   ├── user.py                  # Users + JWT
│   ├── document.py              # PDFs uploadés
│   ├── audit.py                 # Audit runs (JSONB report)
│   └── anomaly.py               # Anomalies dénormalisées
├── schemas/                     # Pydantic request/response
├── api/                         # Routers FastAPI
│   ├── auth.py                  # register, login, refresh, me
│   ├── documents.py             # upload, list, CRUD, start_audit
│   ├── audits.py                # progress, report, pdf, list
│   └── deps.py                  # get_current_user (JWT)
├── services/
│   ├── auth_service.py          # bcrypt + JWT
│   └── storage_service.py       # S3/MinIO via boto3
├── workers/
│   └── audit_task.py            # Celery : OCR → Agents → PDF → BDD
└── core/                        # Moteur d'audit (réutilisé du POC)
    ├── agents/                  # 3 agents Gemini (stateless)
    ├── extractors/              # Mistral OCR client
    ├── prompts/                 # Prompts par agent
    ├── orchestrator.py          # ThreadPoolExecutor parallèle
    ├── pdf_annotator.py         # PyMuPDF annotation
    └── utils.py                 # Retry logic, parsing

alembic/
├── env.py
└── versions/                    # Migrations (versionnées)

tests/
├── conftest.py                  # Fixtures (SQLite in-memory)
├── test_auth_api.py
├── test_documents_api.py
├── test_audits_api.py
├── test_audit_task.py           # Pipeline Celery mocké
├── test_e2e.py                  # Scénarios complets
└── core/                        # Tests du moteur POC
```

## Variables d'environnement

Fichier `.env` à la racine du projet :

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

MAX_UPLOAD_SIZE_MB=50
```

En prod, voir [`.env.prod.example`](../.env.prod.example) à la racine.

## Migrations Alembic

```bash
# Créer une migration après changement de modèle
alembic revision --autogenerate -m "add column X to table Y"

# Appliquer
alembic upgrade head

# Rollback dernière migration
alembic downgrade -1
```

En prod (Docker), les migrations s'exécutent **automatiquement au démarrage** via [`entrypoint.sh`](entrypoint.sh).

## API Endpoints

| Méthode | URL | Description |
|---------|-----|-------------|
| POST | `/api/auth/register` | Créer compte + organisation |
| POST | `/api/auth/login` | Récupère les JWT tokens |
| POST | `/api/auth/refresh` | Renouvelle l'access token |
| GET | `/api/auth/me` | Profil utilisateur courant |
| POST | `/api/documents/upload` | Upload PDF |
| GET | `/api/documents` | Liste (paginée) |
| GET | `/api/documents/{id}` | Détail |
| DELETE | `/api/documents/{id}` | Soft-delete |
| GET | `/api/documents/{id}/download` | Presigned URL |
| POST | `/api/documents/{id}/audit` | Enqueue audit (202) |
| GET | `/api/audits/{id}/progress` | Polling progression |
| GET | `/api/audits/{id}/report` | Rapport JSON complet |
| GET | `/api/audits/{id}/pdf` | Presigned URL du PDF annoté |
| GET | `/api/audits/{id}` | Métadonnées audit |
| GET | `/api/audits` | Liste audits de l'org |
| GET | `/api/health` | Health check (no auth) |

## Tests

```bash
pytest                            # Tous les tests
pytest -v tests/test_e2e.py       # E2E complets
pytest tests/core/                # Moteur d'audit uniquement
```

SQLite in-memory + mocks des APIs externes → tous les tests tournent en ~3s.

## Sécurité

- **Tenant isolation** : toute requête BDD filtre par `organization_id` (couche service)
- **Fichiers** : jamais de serving direct, uniquement presigned URLs (TTL 15 min)
- **Auth** : bcrypt + JWT HS256, refresh token rotation
- **Upload** : validation MIME type + taille max 50 MB
