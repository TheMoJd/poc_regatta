"""
Utilitaires pour le pipeline d'audit financier.
"""

import logging
import random
import re
import time
from typing import Callable, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")

# Timeout par défaut pour les appels API Gemini (en secondes)
GEMINI_API_TIMEOUT = 120


def retry_with_backoff(
    fn: Callable[..., T],
    max_retries: int = 4,
    label: str = "",
    should_retry: Callable[[T], bool] | None = None,
) -> T:
    """
    Exécute fn() avec retry exponential backoff + jitter.

    Args:
        fn: Fonction à exécuter (sans arguments — utiliser un lambda/closure).
        max_retries: Nombre de tentatives supplémentaires après le premier essai.
        label: Libellé pour les logs (ex: "maths/page1_table1").
        should_retry: Fonction optionnelle appelée sur le résultat de fn().
                      Si elle retourne True, on relance un retry même sans exception.
                      Utile pour détecter les réponses vides ou crashs sandbox.

    Returns:
        Le résultat de fn() en cas de succès.

    Raises:
        La dernière exception levée par fn() si tous les retries échouent.
    """
    last_exception = None

    for attempt in range(1 + max_retries):
        if attempt > 0:
            base_wait = min(2**attempt, 30)
            jitter = random.uniform(0, base_wait * 0.5)
            wait = base_wait + jitter
            logger.warning(
                "Retry %d/%d pour %s (attente %.1fs)",
                attempt,
                max_retries,
                label,
                wait,
            )
            time.sleep(wait)

        try:
            result = fn()
            if should_retry and should_retry(result) and attempt < max_retries:
                logger.warning("Résultat insatisfaisant pour %s, retry", label)
                continue
            return result
        except Exception as e:
            last_exception = e
            logger.warning("Erreur sur %s : %s", label, e)
            if attempt >= max_retries:
                raise

    raise last_exception  # unreachable en pratique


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
