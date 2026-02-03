# 🛡️ Financial Audit POC (MAKER Architecture)

Ce projet est un Proof of Concept (POC) visant à automatiser l'audit de slides financières (P&L, Bilans) avec une fiabilité comptable (< 3% de faux positifs).

Il repose sur l'architecture **MAKER** (Massively Decomposed Agentic Processes) et une approche hybride : **Mistral OCR** pour la lecture, **Gemini 3 Pro** pour l'analyse.

---

## 🏗️ Architecture Technique

Le système suit un pipeline séquentiel strict pour éviter les hallucinations :

1.  **Input :** PDF Financier (Slides).
2.  **Layer 1 - Extraction (Les Yeux) :**
    * API **Mistral OCR** : Conversion du PDF en Markdown structuré (préservation parfaite des tableaux).
    * *Pourquoi ?* Taux de précision >96% sur les tableaux vs ~90% pour les modèles vision classiques.
3.  **Layer 2 - Orchestration :**
    * Script Python : Découpage du Markdown, routing des données.
4.  **Layer 3 - Micro-Agents (Le Cerveau) :**
    * Utilisation de **Gemini 3 Pro** via des prompts spécialisés.
    * **Agent Maths :** Génère du code Python pour vérifier les sommes (déterministe).
    * **Agent Sémantique :** Vérifie la cohérence Texte vs Chiffre.
    * **Agent Cross-Check :** Vérifie la cohérence des KPIs inter-pages (Stateful).
5.  **Output :** Rapport d'audit textuel (JSON/Markdown) affiché dans une Web App Streamlit.

---

## 📂 Structure du Projet

```text
financial-audit-poc/
├── input/                  # Déposez vos PDF ici
├── output/                 # Rapports générés (logs, md, json)
├── src/
│   ├── app.py              # Frontend Streamlit (Phase 2)
│   ├── main.py             # Point d'entrée CLI (Phase 1)
│   ├── core/
│   │   ├── orchestrator.py # Logique de pipeline
│   │   └── utils.py        # Helpers (PyMuPDF image conversion)
│   ├── extractors/
│   │   └── mistral_client.py # Client API Mistral OCR
│   └── agents/             # Les Micro-Agents Gemini
│       ├── maths_auditor.py
│       ├── semantic_auditor.py
│       ├── cross_checker.py
│       └── meta_judge.py   # Filtrage des faux positifs
├── tests/                  # Tests unitaires (pytest)
├── .env                    # Clés API (Non versionné)
├── CLAUDE.md               # Instructions de coding pour Claude Code
├── requirements.txt
└── README.md