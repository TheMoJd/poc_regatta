# Regatta — Financial Audit SaaS

Plateforme multi-tenant d'audit automatise de documents financiers (P&L, Bilans). Upload un PDF, extraction OCR via Mistral, analyse par 3 agents Gemini en parallele, et generation d'un PDF annote avec les anomalies detectees.

**Stack :** Next.js 14 + FastAPI + Celery + PostgreSQL + Redis + MinIO + Mistral OCR + Gemini 2.5 Pro

---

## Architecture

```
                          ┌─────────────┐
                          │   Frontend   │
                          │  (Next.js)   │
                          └──────┬───────┘
                                 │ REST API (JWT)
                          ┌──────▼───────┐
                          │   Backend    │
                          │  (FastAPI)   │
                          └──┬───────┬───┘
                             │       │ Celery task
                        ┌────▼──┐ ┌──▼─────────┐
                        │  DB   │ │   Worker    │
                        │(PG)  │ │  (Celery)   │
                        └───────┘ └──────┬──────┘
                                         │
                              ┌──────────▼──────────┐
                              │   Mistral OCR        │
                              │   PDF → Markdown     │
                              └──────────┬──────────┘
                                         │
                              ThreadPoolExecutor (parallel)
                               ┌─────────┼─────────┐
                               ▼         ▼         ▼
                          Agent Maths  Agent     Agent
                         (code exec) Semantique Cross-slide
                               │         │         │
                               └─────────┼─────────┘
                                         ▼
                              PDF annote + Rapport JSON
                                    → S3 (MinIO)
```

**Pipeline :**
1. **Upload** — Le frontend envoie le PDF via l'API
2. **Stockage** — Le backend sauvegarde dans S3 (MinIO) et retourne 202 Accepted
3. **OCR** — Le worker Celery envoie le PDF a Mistral OCR → Markdown structure
4. **Audit** — 3 agents Gemini en parallele :
   - **Maths** — genere du Python pour verifier les sommes (code execution)
   - **Semantique** — coherence texte/chiffres + orthographe
   - **Cross-slide** — coherence inter-pages (KPIs, libelles, dates)
5. **Output** — PDF annote avec anomalies surlignees + rapport JSON en base

---

## Structure du projet

```text
regatta/
├── backend/                # FastAPI + Celery + PostgreSQL
│   ├── app/
│   │   ├── main.py         # FastAPI entry point
│   │   ├── config.py       # pydantic-settings
│   │   ├── database.py     # SQLAlchemy engine + session
│   │   ├── celery_app.py   # Celery + Redis config
│   │   ├── models/         # SQLAlchemy ORM (5 tables)
│   │   ├── schemas/        # Pydantic request/response
│   │   ├── api/            # Routers (auth, documents, audits)
│   │   ├── services/       # Business logic (auth, storage)
│   │   ├── workers/        # Celery tasks (audit pipeline)
│   │   └── core/           # Moteur d'audit (stateless)
│   │       ├── agents/     # MathsAuditor, SemanticAuditor, CrossChecker
│   │       ├── extractors/ # MistralOCRClient
│   │       ├── prompts/    # Prompts systeme + utilisateur
│   │       ├── orchestrator.py
│   │       ├── pdf_annotator.py
│   │       └── utils.py
│   ├── alembic/            # Migrations DB
│   ├── tests/              # Tests backend (pytest)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/               # Next.js 14 + TypeScript + Tailwind
│   ├── src/
│   │   ├── app/            # Pages (login, dashboard, resultats audit)
│   │   ├── components/     # Composants React
│   │   ├── lib/            # API client, auth store, utils
│   │   └── hooks/
│   ├── Dockerfile
│   └── package.json
├── poc/                    # Legacy POC (Streamlit) — conserve pour debug
│   ├── src/
│   ├── tests/
│   └── requirements.txt
├── docker-compose.yml      # PG + Redis + MinIO + Backend + Worker + Flower + Frontend
└── .env                    # Cles API (non versionne)
```

---

## Installation

### Prerequis
- Docker & Docker Compose
- Cles API : Gemini et Mistral

### Demarrage rapide (Docker)

```bash
git clone https://github.com/TheMoJd/poc_regatta.git
cd poc_regatta
cp .env.example .env  # Remplir les cles API
docker compose up -d
```

Services disponibles :
| Service   | URL                     |
|-----------|-------------------------|
| Frontend  | http://localhost:3000    |
| API       | http://localhost:8000    |
| API Docs  | http://localhost:8000/docs |
| Flower    | http://localhost:5555    |
| MinIO     | http://localhost:9001    |

### Developpement local (sans Docker)

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Worker (dans un autre terminal)
celery -A app.celery_app worker --loglevel=info --pool=solo

# Frontend
cd frontend
npm install
npm run dev
```

> Les services infra (PG, Redis, MinIO) doivent tourner : `docker compose up db redis minio -d`

### Configuration

Creer un fichier `.env` a la racine :

```env
# API Keys
GEMINI_API_KEY=votre_cle_gemini
MISTRAL_API_KEY=votre_cle_mistral

# Auth
JWT_SECRET=change_me_in_production

# Database
DATABASE_URL=postgresql://regatta:regatta_dev@localhost:5432/regatta

# Redis
REDIS_URL=redis://localhost:6379/0

# S3 / MinIO
S3_ENDPOINT=http://localhost:9000
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin
S3_BUCKET=regatta
```

---

## Tests

```bash
cd backend

# Tests unitaires (mocked, ~3s)
pytest -v

# Tests du moteur d'audit uniquement
pytest tests/core/ -v
```

---

## Deploiement

Docker-based sur Render :
- **Backend** : Docker web service (`backend/Dockerfile`)
- **Worker** : Meme image, commande differente (`celery worker`)
- **Frontend** : Static site ou Docker
- **Database** : Render PostgreSQL (managed)
- **Redis** : Render Redis (managed)
- **Storage** : Cloudflare R2 (S3-compatible)

---

## Legacy POC (Streamlit)

Le POC original est conserve dans `poc/` pour le debug et les tests isoles des agents.

```bash
cd poc
pip install -r requirements.txt
streamlit run src/app.py        # App Streamlit
pytest tests/ -v                # 98 tests unitaires
```
