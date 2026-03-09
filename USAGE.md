# Guide d'utilisation

## Prerequis

1. **Python 3.10+** installe
2. **Environnement virtuel** active
3. **Cles API** configurees dans `.env` :
   ```env
   GEMINI_API_KEY=votre_cle_gemini
   MISTRAL_API_KEY=votre_cle_mistral
   ```

## Installation

```bash
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux/Mac
pip install -r requirements.txt
```

## Application Streamlit

```bash
streamlit run src/app.py
```

Accessible sur `http://localhost:8501`.

### Flow en une etape

1. **Upload** un PDF financier (P&L, Bilan, etc.)
2. **Cliquer** "Lancer l'audit complet"
3. Le pipeline s'execute automatiquement :
   - Phase 1 : Extraction OCR (Mistral API)
   - Phase 2 : Audit multi-agents en parallele (Gemini)
     - Agent Maths (verification arithmetique via code execution)
     - Agent Semantique (coherence texte/chiffres)
     - Agent Cross-slide (coherence inter-pages)
4. **Resultats** affiches avec metriques, anomalies par page, et coherence inter-pages
5. **Export** : rapport JSON ou extraction OCR Markdown

### Pages de test isolees

Chaque agent a sa propre page de test dans la sidebar Streamlit :
- **Maths Auditor** : coller un tableau Markdown pour tester la verification arithmetique
- **Semantic Auditor** : coller une page complete pour tester la coherence semantique
- **Cross-slide Auditor** : coller le document complet pour tester la coherence inter-pages

### Options avancees (sidebar)

- **Format des tableaux** : markdown (defaut) ou html
- **Detection d'images** : activee par defaut
- **Pretraitement contraste** : utile pour les PDFs avec fonds colores

## Utilisation programmatique

### Extraction OCR seule

```python
from src.extractors.mistral_client import MistralOCRClient

client = MistralOCRClient()
result = client.extract_from_file("input/document.pdf")
client.save_to_file(result, "output/extraction.json", output_format="json")
client.save_to_file(result, "output/extraction.md", output_format="markdown")
```

### Audit complet (OCR + Agents)

```python
from src.core.orchestrator import AuditOrchestrator

orchestrator = AuditOrchestrator()
report = orchestrator.audit_pdf("input/document.pdf")
print(report.to_dict())
```

### Audit depuis des bytes (upload)

```python
report = orchestrator.audit_pdf_bytes(file_bytes, "document.pdf")
```

## Deploiement (Render)

Le projet se deploie sur Render (free tier) :

1. Push sur GitHub (repo prive OK)
2. Sur render.com : New → Web Service → connecter le repo
3. Render detecte `render.yaml` automatiquement
4. Ajouter les variables d'environnement : `GEMINI_API_KEY`, `MISTRAL_API_KEY`
5. Deploy — URL publique generee automatiquement

**Note :** Free tier = l'app s'eteint apres 15 min d'inactivite, redemarrage en ~30s.

## Formats de sortie

### Rapport d'audit (JSON)

```json
{
  "document_id": "mon_document",
  "audit_date": "2026-03-09",
  "pages": [
    {
      "page_number": 1,
      "status": "FLAGGED",
      "anomalies": [
        {
          "id": "err_1",
          "category": "MATH",
          "severity": "CRITICAL",
          "description": "Somme incorrecte...",
          "context": "page1_table1"
        }
      ]
    }
  ],
  "cross_slide_anomalies": [...],
  "summary": {
    "total_pages": 5,
    "total_anomalies": 3,
    "pages_flagged": 2,
    "pages_clean": 3,
    "cross_slide_anomalies": 1
  }
}
```

### Extraction OCR (Markdown)

```markdown
## Page 1

[Contenu texte + tableaux preserves]

---

## Page 2
...
```
