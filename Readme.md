# 🛡️ Financial Audit POC (MAKER Architecture)

Ce projet est un Proof of Concept (POC) visant à automatiser l'audit de slides financières (P&L, Bilans) avec une fiabilité comptable (< 3% de faux positifs).

Il repose sur l'architecture **MAKER** (Massively Decomposed Agentic Processes) et une approche hybride : **Mistral OCR** pour la lecture, **Gemini** (`gemini-3-flash-preview`) pour l'analyse.

---

## 🏗️ Architecture Technique

Le système suit un pipeline **parallèle** pour maximiser la vitesse d'audit :

1.  **Input :** PDF Financier (Slides).
2.  **Layer 1 - Extraction (Les Yeux) :**
    * API **Mistral OCR** : Conversion du PDF en Markdown structuré (préservation parfaite des tableaux).
    * *Pourquoi ?* Taux de précision >96% sur les tableaux vs ~90% pour les modèles vision classiques.
3.  **Layer 2 - Orchestration (ThreadPoolExecutor) :**
    * Python : Découpage du Markdown, soumission parallèle de tous les appels Gemini (max 10 workers simultanés).
4.  **Layer 3 - Micro-Agents (Le Cerveau) :**
    * Utilisation de **`gemini-3-flash-preview`** via des prompts spécialisés.
    * **Agent Maths :** Génère du code Python pour vérifier les sommes (déterministe) — sortie JSON structurée.
    * **Agent Sémantique :** Vérifie la cohérence Texte vs Chiffre + orthographe.
    * **Agent Cross-Check :** Vérifie la cohérence des KPIs inter-pages (Stateful) — *à venir*.
5.  **Output :** Rapport d'audit affiché dans une Web App Streamlit.

---

## 📂 Structure du Projet

```text
financial-audit-poc/
├── input/                  # Déposez vos PDF ici
├── output/                 # Rapports générés (logs, md, json)
├── scripts/
│   └── manual_audit.py     # Test manuel end-to-end avec vraie API
├── src/
│   ├── app.py              # Frontend Streamlit
│   ├── main.py             # Point d'entrée CLI
│   ├── core/
│   │   ├── orchestrator.py # Pipeline PDF → OCR → Agents parallèles → Rapport
│   │   └── utils.py        # Parsing des tableaux Mistral OCR
│   ├── extractors/
│   │   └── mistral_client.py # Client API Mistral OCR
│   ├── prompts/
│   │   ├── maths_auditor_prompt.py   # Prompt Gemini — vérification arithmétique
│   │   └── semantic_auditor_prompt.py # Prompt Gemini — cohérence texte/chiffres
│   └── agents/             # Les Micro-Agents Gemini
│       ├── maths_auditor.py    # ✅ Implémenté (Code Execution + JSON structuré)
│       ├── semantic_auditor.py # ✅ Implémenté (cohérence + orthographe)
│       ├── cross_checker.py    # 🔜 À venir
│       └── meta_judge.py       # 🔜 À venir
├── tests/
│   ├── fixtures/           # Tableaux P&L et pages de test (avec erreurs documentées)
│   ├── conftest.py         # Fixtures pytest
│   ├── test_maths_auditor.py             # 43 tests unitaires MathsAuditor
│   ├── test_semantic_auditor.py          # 24 tests unitaires SemanticAuditor
│   ├── test_orchestrator.py              # 16 tests unitaires Orchestrator
│   └── test_maths_auditor_integration.py # Tests d'intégration (vraie API)
├── .env                    # Clés API (Non versionné)
├── pytest.ini              # Configuration pytest
├── CLAUDE.md               # Instructions de coding pour Claude Code
├── requirements.txt
└── README.md

---

## Installation

### Prérequis
- Python 3.10+
- Clés API : Gemini et Mistral

### 1. Cloner le projet

```bash
git clone <url-du-repo>
cd poc_regatta
```

### 2. Créer et activer l'environnement virtuel

**Windows :**
```bash
python -m venv .venv
.venv\Scripts\activate
```

**Linux/Mac :**
```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Installer les dépendances

```bash
pip install -r requirements.txt
```

### 4. Configurer les variables d'environnement

Créer un fichier `.env` à la racine du projet :

```env
GEMINI_API_KEY=votre_cle_gemini
MISTRAL_API_KEY=votre_cle_mistral
```

---

## Utilisation

### Lancer l'application Streamlit (Interface Web)

```bash
streamlit run src/app.py
```

L'application sera accessible sur `http://localhost:8501`

### Tester l'agent Maths Auditor (manuel, vraie API)

```bash
python -m scripts.manual_audit
```

Les résultats seront sauvegardés dans `output/audit_results_[timestamp].md`

---

## Tests

### Tests unitaires (mocks, ~3s)

```bash
pytest tests/test_maths_auditor.py tests/test_semantic_auditor.py tests/test_orchestrator.py -v
```

83 tests — aucun appel API. À utiliser au quotidien pendant le développement.

### Tests d'intégration (vraie API Gemini)

```bash
pytest -m integration -v
```

Appellent la vraie API Gemini sur des fixtures P&L avec des erreurs documentées. À lancer avant une release pour valider le comportement réel du modèle.

---

## Structure des fichiers générés

- `input/` : Déposez vos fichiers PDF ou Markdown extraits ici
- `output/` : Contient les rapports d'audit générés automatiquement