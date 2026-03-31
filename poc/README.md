# POC Streamlit — Financial Audit

> **Ce dossier contient le prototype Streamlit original.** Il est conservé pour le debug et les tests isolés des agents. L'application de production est dans `backend/` et `frontend/`.

## Lancer le POC

```bash
cd poc
pip install -r requirements.txt
streamlit run src/app.py
```

## Lancer les tests du moteur d'audit

```bash
cd poc
pytest tests/ -v
```

## Structure

```
poc/
├── src/
│   ├── app.py              # App Streamlit principale
│   ├── main.py             # CLI extraction OCR
│   ├── agents/             # 3 agents Gemini (maths, semantic, cross-slide)
│   ├── core/               # Orchestrateur + PDF annotator
│   ├── extractors/         # Mistral OCR client
│   ├── prompts/            # Prompts pour chaque agent
│   └── pages/              # Pages Streamlit (test isolé par agent)
├── tests/                  # Tests unitaires (mocked Gemini)
├── scripts/                # Scripts utilitaires
├── .streamlit/             # Config Streamlit
├── requirements.txt        # Dépendances Python (POC uniquement)
└── pytest.ini              # Config pytest
```
