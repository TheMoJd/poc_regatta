# Redline AI — Financial Audit SaaS

Plateforme multi-tenant d'audit automatisé de documents financiers (P&L, Bilans). Upload un PDF, extraction OCR via Mistral, analyse par 3 agents Gemini en parallèle, et génération d'un PDF annoté avec les anomalies détectées.

**Stack :** Next.js 14 · FastAPI · Celery · PostgreSQL · Redis · Cloudflare R2 (prod) / MinIO (dev) · Mistral OCR · Gemini 2.5 Pro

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
                        │ (PG)  │ │  (Celery)   │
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
                         (code exec) Sémantique Cross-slide
                               │         │         │
                               └─────────┼─────────┘
                                         ▼
                              PDF annoté + Rapport JSON
                                    → S3 (R2/MinIO)
```

**Pipeline :**
1. **Upload** — Le frontend envoie le PDF via l'API
2. **Stockage** — Le backend sauvegarde dans S3 et retourne 202 Accepted
3. **OCR** — Le worker Celery envoie le PDF à Mistral OCR → Markdown structuré
4. **Audit** — 3 agents Gemini en parallèle :
   - **Maths** — génère du Python pour vérifier les sommes (code execution)
   - **Sémantique** — cohérence texte/chiffres + orthographe
   - **Cross-slide** — cohérence inter-pages (KPIs, libellés, dates)
5. **Output** — PDF annoté avec anomalies surlignées + rapport JSON en base

---

## Structure du projet

```text
regatta/
├── backend/                # FastAPI + Celery + PostgreSQL
├── frontend/               # Next.js 14 + TypeScript + Tailwind
├── poc/                    # Legacy POC Streamlit (debug only)
├── docker-compose.yml      # Dev infra (PG + Redis + MinIO)
├── docker-compose.prod.yml # Stack complète prod (VPS)
├── Caddyfile               # Reverse proxy + HTTPS auto (si domaine)
├── render.yaml             # Config déploiement Render
├── .env.prod.example       # Template variables de prod
└── .env                    # Clés API dev (non versionné)
```

Voir [backend/README.md](backend/README.md) et [frontend/README.md](frontend/README.md) pour le détail de chaque service.

---

## Démarrage rapide (dev local)

### Prérequis
- Docker & Docker Compose
- Python 3.11+ et Node 20+ (si vous voulez hors Docker)
- Clés API : [Gemini](https://aistudio.google.com/apikey) et [Mistral](https://console.mistral.ai)

### 1. Cloner et configurer

```bash
git clone git@github.com:TheMoJd/poc_regatta.git
cd poc_regatta
cp .env.example .env   # Remplir GEMINI_API_KEY et MISTRAL_API_KEY
```

### 2. Lancer l'infrastructure

```bash
docker compose up db redis minio -d
```

### 3. Backend (terminal 1)

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 4. Worker Celery (terminal 2)

```bash
cd backend
celery -A app.celery_app worker --loglevel=info --pool=solo
```

### 5. Frontend (terminal 3)

```bash
cd frontend
npm install
npm run dev
```

### Accès

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| API Swagger | http://localhost:8000/docs |
| MinIO Console | http://localhost:9001 (minioadmin / minioadmin) |

---

## Tests

```bash
cd backend
pytest -v                          # Tous les tests
pytest tests/test_e2e.py -v        # Scénarios E2E complets
pytest tests/core/ -v              # Moteur d'audit uniquement
```

Les tests utilisent SQLite in-memory et mockent tous les appels API externes (~3s).

---

## Déploiement

### Option 1 — VPS (Hetzner recommandé, ~€5/mois)

Déploiement via Docker Compose avec tous les services sur une seule machine.

**Quick steps** :

```bash
# Sur le VPS (Ubuntu 24.04, Docker installé)
git clone git@github.com:TheMoJd/poc_regatta.git
cd poc_regatta
cp .env.prod.example .env.prod
nano .env.prod                    # Remplir secrets + URLs

# Autoriser les ports (sans HTTPS pour commencer)
sudo ufw allow 80/tcp && sudo ufw allow 8080/tcp

# Lancer
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

**Mise à jour** :

```bash
git pull
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

**Backups PostgreSQL** (cron journalier) :

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod exec -T db \
  pg_dump -U regatta regatta | gzip > backup_$(date +%Y%m%d).sql.gz
```

Voir [.env.prod.example](.env.prod.example) pour la liste complète des variables.

### Option 2 — Render (~$28/mois)

Configuration Docker via `render.yaml`. Créer les services manuellement dans le Dashboard Render avec :
- Root Directory : `backend` (pour API + Worker) et `frontend`
- Runtime : Docker
- PostgreSQL managé Render, Redis externe (Upstash), Storage Cloudflare R2

### Storage (toujours requis en prod)

Les PDFs uploadés sont stockés sur un bucket S3-compatible. En prod, utiliser **Cloudflare R2** (free tier généreux, pas de frais d'egress) :

1. [dash.cloudflare.com](https://dash.cloudflare.com) → R2 → Create bucket `regatta`
2. Manage R2 API Tokens → Create token (Object Read & Write)
3. Renseigner dans `.env.prod` :
   - `S3_ENDPOINT=https://<account-id>.r2.cloudflarestorage.com`
   - `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_BUCKET=regatta`

---

## Legacy POC (Streamlit)

Le POC original est conservé dans `poc/` pour le debug isolé des agents.

```bash
cd poc
pip install -r requirements.txt
streamlit run src/app.py           # App Streamlit
pytest tests/ -v                   # Tests du moteur d'audit
```
