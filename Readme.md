# Financial Audit POC

Automatisation de l'audit de documents financiers (P&L, Bilans) via une architecture micro-agents. Extraction OCR + 3 agents d'analyse en parallele.

**Stack :** Mistral OCR + Gemini 2.5 Pro + Streamlit + Python

---

## Architecture

```
PDF ──> Mistral OCR ──> Markdown structure
                              │
                    ThreadPoolExecutor (10 workers)
                     ┌────────┼────────┐
                     ▼        ▼        ▼
               Agent Maths  Agent    Agent
              (code exec)  Semantique Cross-slide
                     │        │        │
                     └────────┼────────┘
                              ▼
                      Rapport d'audit
                        (Streamlit)
```

**Pipeline :**
1. **Extraction** — Mistral OCR : PDF → Markdown (tableaux preserves, >96% precision)
2. **Orchestration** — Python : parallelisation de tous les appels Gemini
3. **Agent Maths** — Gemini 2.5 Pro (code execution) : genere du Python pour verifier les sommes
4. **Agent Semantique** — Gemini 2.5 Pro : coherence texte/chiffres + orthographe
5. **Agent Cross-slide** — Gemini 2.5 Pro : coherence inter-pages (KPIs, libelles, dates)
6. **Output** — Rapport d'audit dans Streamlit avec export JSON/Markdown

---

## Structure du projet

```text
poc_regatta/
├── src/
│   ├── app.py                  # Frontend Streamlit (flow unique OCR+Audit)
│   ├── main.py                 # Point d'entree CLI
│   ├── core/
│   │   ├── orchestrator.py     # Pipeline PDF → OCR → Agents paralleles → Rapport
│   │   └── utils.py            # Parsing des tableaux Mistral OCR
│   ├── extractors/
│   │   └── mistral_client.py   # Client API Mistral OCR
│   ├── prompts/
│   │   ├── maths_auditor_prompt.py        # Prompt — verification arithmetique
│   │   ├── semantic_auditor_prompt.py     # Prompt — coherence texte/chiffres
│   │   └── cross_slide_auditor_prompt.py  # Prompt — coherence inter-pages
│   ├── agents/
│   │   ├── maths_auditor.py       # Agent A — Code Execution + JSON structure
│   │   ├── semantic_auditor.py    # Agent B — Analyse semantique
│   │   └── cross_checker.py      # Agent C — Coherence inter-pages (Pydantic)
│   └── pages/
│       ├── 1_Maths_Auditor.py          # Page test isolee Agent A
│       ├── 2_Semantic_Auditor.py       # Page test isolee Agent B
│       └── 2_Cross_Slide_Auditor.py    # Page test isolee Agent C
├── tests/
│   ├── fixtures/                # Tableaux P&L de test (avec erreurs documentees)
│   ├── test_maths_auditor.py              # 43 tests unitaires
│   ├── test_semantic_auditor.py           # 24 tests unitaires
│   ├── test_cross_slide_auditor.py        # 15 tests unitaires
│   ├── test_orchestrator.py               # 16 tests unitaires
│   └── test_maths_auditor_integration.py  # Tests d'integration (vraie API)
├── .streamlit/
│   └── config.toml             # Config Streamlit (theme, upload, headless)
├── render.yaml                 # Config deploiement Render
├── requirements.txt
├── .env                        # Cles API (non versionne)
└── README.md
```

---

## Installation

### Prerequis
- Python 3.10+
- Cles API : Gemini et Mistral

### Setup

```bash
git clone https://github.com/TheMoJd/poc_regatta.git
cd poc_regatta
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux/Mac
source .venv/bin/activate

pip install -r requirements.txt
```

### Configuration

Creer un fichier `.env` a la racine :

```env
GEMINI_API_KEY=votre_cle_gemini
MISTRAL_API_KEY=votre_cle_mistral
```

---

## Utilisation

### Application web (Streamlit)

```bash
streamlit run src/app.py
```

Accessible sur `http://localhost:8501`. Upload un PDF → un clic lance OCR + audit complet.

### CLI

```bash
python -m scripts.manual_audit
```

---

## Deploiement (Render)

Le projet est configure pour un deploiement sur Render (free tier).

1. Push le repo sur GitHub (prive)
2. Sur render.com : New → Web Service → connecter le repo
3. Render detecte `render.yaml` automatiquement
4. Ajouter les variables d'environnement : `GEMINI_API_KEY`, `MISTRAL_API_KEY`
5. Deploy

**Start command :** `streamlit run src/app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true`

---

## Tests

### Tests unitaires (~3s, aucun appel API)

```bash
pytest tests/ -v
```

98 tests couvrant les 3 agents + orchestrateur.

### Tests d'integration (vraie API Gemini)

```bash
pytest -m integration -v
```
