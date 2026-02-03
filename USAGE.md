# Guide d'Utilisation - Extraction OCR

## 📋 Prérequis

1. **Python 3.10+** installé
2. **Environnement virtuel** activé
3. **Clé API Mistral** configurée dans `.env`

## 🚀 Installation

```bash
# Activer l'environnement virtuel (Windows)
.venv\Scripts\activate

# Installer les dépendances
pip install -r requirements.txt
```

## 🔧 Configuration

Créer un fichier `.env` à la racine du projet :

```env
MISTRAL_API_KEY=votre_cle_api_mistral
GEMINI_API_KEY=votre_cle_api_gemini
```

## 📄 Utilisation

### Extraction depuis un fichier local

```bash
# Placer votre PDF dans le dossier input/
# Puis exécuter :
python src/main.py
```

Le script va :
1. Charger le PDF depuis `input/Slides de tests.pdf`
2. L'uploader vers l'API Mistral OCR
3. Extraire le contenu (texte + tableaux structurés)
4. Sauvegarder les résultats dans `output/`

### Utilisation programmatique

```python
from src.extractors.mistral_client import MistralOCRClient

# Initialiser le client
ocr_client = MistralOCRClient()

# Extraire depuis un fichier local
result = ocr_client.extract_from_file(
    pdf_path="input/mon_document.pdf",
    table_format="markdown",  # ou "html"
    extract_header=False,
    extract_footer=False,
    include_images=True
)

# Sauvegarder les résultats
ocr_client.save_to_file(result, "output/extraction.json", format="json")
ocr_client.save_to_file(result, "output/extraction.md", format="markdown")
```

### Extraction depuis une URL publique

```python
result = ocr_client.extract_from_url(
    pdf_url="https://example.com/document.pdf",
    table_format="markdown"
)
```

## 📊 Formats de sortie

### JSON
Structure complète avec métadonnées :
```json
{
  "status": "success",
  "pages": [
    {
      "page_number": 1,
      "content": "...",
      "tables": [...]
    }
  ],
  "tables": [...],
  "images": [...],
  "metadata": {
    "total_pages": 5,
    "model": "mistral-ocr-latest"
  }
}
```

### Markdown
Format lisible avec tableaux préservés :
```markdown
# OCR Extraction Results

## Page 1

[Contenu de la page]

### Tables on Page 1

| Colonne 1 | Colonne 2 |
| --------- | --------- |
| Valeur 1  | Valeur 2  |
```

## 🔍 Fonctionnalités

- ✅ **Extraction haute fidélité** : Préserve la structure des tableaux financiers
- ✅ **Format Markdown/HTML** : Tableaux structurés pour parsing facile
- ✅ **Images** : Extraction optionnelle des images avec base64
- ✅ **Headers/Footers** : Extraction séparée optionnelle
- ✅ **Métadonnées** : Informations sur le document et l'extraction

## 📝 Notes

- L'API Mistral OCR nécessite un upload préalable du fichier avec `purpose="ocr"`
- Les fichiers uploadés sont temporaires et gérés par l'API Mistral
- Pour les PDF volumineux, l'extraction peut prendre quelques secondes
- Les tableaux financiers complexes sont extraits avec >96% de précision
