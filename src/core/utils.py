"""
Utilitaires pour le pipeline d'audit financier.
"""

import re


def extract_table_markdown(raw_content: str) -> str:
    """
    Extrait le markdown brut d'un tableau depuis le format de sortie OCR.

    Le MistralOCRClient stocke les tables sous deux formes possibles :
    - Markdown brut : "| Col1 | Col2 |\\n| --- | --- |\\n..."
    - Repr. objet  : "id='tbl-0.md' content=\\"| Col1 |...\\" format_='markdown'"

    MathsAuditor attend du markdown brut. Cette fonction normalise les deux cas.

    Args:
        raw_content: Contenu brut de la table depuis extraction_result["tables"][n]["content"]

    Returns:
        Le tableau au format markdown (lignes séparées par \\n)
    """
    if not raw_content or not raw_content.strip():
        return ""

    stripped = raw_content.strip()

    # Cas 1 : déjà du markdown brut (commence par un pipe)
    if stripped.startswith("|"):
        return stripped

    # Cas 2 : format objet OCR — id='...' content="..." format_='...'
    # On essaie avec guillemets doubles puis simples
    match = re.search(r'content="(.+?)"\s+format_=', stripped, re.DOTALL)
    if not match:
        match = re.search(r"content='(.+?)'\s+format_=", stripped, re.DOTALL)

    if match:
        return match.group(1).replace("\\n", "\n")

    # Fallback : retourner tel quel
    return stripped
