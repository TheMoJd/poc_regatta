"""
Agent Maths Auditor - Vérifie les calculs dans les tableaux financiers.
Utilise Gemini 3 Pro avec Code Execution pour générer et exécuter du code Python.
"""

import json
import logging
import os
import re
import time
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

from google import genai
from google.genai.types import (
    Tool,
    ToolCodeExecution,
    GenerateContentConfig,
)

from src.prompts.maths_auditor_prompt import (
    MATHS_AUDITOR_SYSTEM_PROMPT,
    MATHS_AUDITOR_USER_PROMPT_TEMPLATE,
)


@dataclass
class MathsAuditResult:
    """Résultat de l'audit mathématique."""
    table_id: str
    executable_code: Optional[str]
    execution_result: Optional[str]
    summary: str
    errors_found: list[dict]
    raw_response: str


class MathsAuditor:
    """
    Agent responsable de la vérification mathématique des tableaux financiers.
    Utilise Gemini avec Code Execution pour générer et exécuter du code Python.
    """

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialise l'agent Maths Auditor.

        Args:
            api_key: Clé API Gemini. Si None, utilise GEMINI_API_KEY depuis .env
        """
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY non trouvée dans l'environnement")

        self.client = genai.Client(api_key=self.api_key)
        self.model_id = "gemini-2.5-pro"  # Modèle production, meilleur raisonnement pour l'audit financier complexe

        # Configuration du tool Code Execution
        self.code_execution_tool = Tool(code_execution=ToolCodeExecution())

    @staticmethod
    def _detect_pct_columns(table_markdown: str) -> list[str]:
        """
        Pré-détecte les colonnes de variation/pourcentage depuis les headers du tableau.
        Exécuté côté Python (fiable) pour compenser les erreurs Unicode de Gemini.
        """
        pct_cols = []
        for line in table_markdown.strip().split('\n'):
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if len(cells) <= 1:
                continue
            if all(set(c) <= set('- :') for c in cells):
                continue
            # Première ligne multi-cellules = headers
            for h in cells[1:]:
                h_clean = h.strip()
                h_lower = h_clean.lower()
                if (any(kw in h_lower for kw in ['var', '%', 'evol', 'crois', 'delta', 'pp'])
                        or re.search(r'\d{2}[-/.]\d{2}', h_clean)):
                    pct_cols.append(h_clean)
            break
        return pct_cols

    def audit_table(
        self, table_markdown: str, table_id: str = "table_1", max_retries: int = 4
    ) -> MathsAuditResult:
        """
        Audite un tableau financier en générant et exécutant du code Python.

        Args:
            table_markdown: Le tableau au format Markdown
            table_id: Identifiant du tableau pour le tracking
            max_retries: Nombre de retries en cas de crash sandbox (défaut: 2)

        Returns:
            MathsAuditResult avec le code généré, résultats et erreurs trouvées
        """
        # Pré-détecter les colonnes pct côté Python (fiable, pas de problème Unicode)
        pct_cols = self._detect_pct_columns(table_markdown)
        pct_hint = ""
        if pct_cols:
            pct_hint = (
                f"\n\nATTENTION — Classification des colonnes (determinee par le systeme) :\n"
                f"Les colonnes suivantes sont des variations/pourcentages et DOIVENT etre dans pct_cols "
                f"(PAS dans numeric_cols) : {pct_cols}\n"
                f"NE les inclus PAS dans numeric_cols, meme si ton code de detection ne les attrape pas."
            )

        user_prompt = MATHS_AUDITOR_USER_PROMPT_TEMPLATE.format(
            table_markdown=table_markdown
        ) + pct_hint

        for attempt in range(1 + max_retries):
            if attempt > 0:
                wait = min(2 ** attempt, 30)  # Backoff exponentiel : 2s, 4s, 8s, 16s, 30s
                logger.warning("🔄 Retry %d/%d pour %s (attente %ds)", attempt, max_retries, table_id, wait)
                time.sleep(wait)

            try:
                response = self.client.models.generate_content(
                    model=self.model_id,
                    contents=user_prompt,
                    config=GenerateContentConfig(
                        system_instruction=MATHS_AUDITOR_SYSTEM_PROMPT,
                        tools=[self.code_execution_tool],
                        temperature=0,
                    ),
                )
            except Exception as api_err:
                logger.warning("🌐 Erreur API Gemini sur %s : %s", table_id, api_err)
                if attempt < max_retries:
                    continue  # Retry sur erreur réseau / API
                raise  # Dernier essai : on remonte l'erreur

            executable_code = None
            execution_result = None
            text_parts = []

            if hasattr(response, 'candidates') and response.candidates:
                for candidate in response.candidates:
                    if hasattr(candidate, 'content') and candidate.content:
                        for part in (candidate.content.parts or []):
                            if hasattr(part, 'text') and part.text:
                                text_parts.append(part.text)
                            if hasattr(part, 'executable_code') and part.executable_code:
                                executable_code = part.executable_code.code
                            if hasattr(part, 'code_execution_result') and part.code_execution_result:
                                execution_result = part.code_execution_result.output

            raw_text = "\n".join(text_parts)
            errors_found = self._parse_errors(execution_result)

            # Vérifier si Gemini a répondu en texte au lieu d'exécuter du code
            no_execution = executable_code is None and execution_result is None
            is_crash = any(e.get("type") == "code_execution_error" for e in errors_found)

            if not is_crash and not no_execution:
                break  # Succès : code exécuté sans crash

            # Retry nécessaire : crash sandbox, pas d'exécution, ou erreur API
            if attempt < max_retries:
                if no_execution:
                    logger.warning("⚠️ Gemini a répondu en texte sans exécuter de code sur %s", table_id)
                else:
                    logger.warning("💥 Crash sandbox sur %s", table_id)
            else:
                if no_execution:
                    logger.error("⚠️ Gemini n'a pas exécuté de code sur %s après %d tentatives.", table_id, max_retries + 1)
                else:
                    logger.error("💥 Crash sandbox sur %s après %d tentatives, abandon.", table_id, max_retries + 1)

        summary = self._generate_summary(raw_text, errors_found)

        return MathsAuditResult(
            table_id=table_id,
            executable_code=executable_code,
            execution_result=execution_result,
            summary=summary,
            errors_found=errors_found,
            raw_response=raw_text,
        )

    def _parse_errors(self, execution_result: Optional[str]) -> list[dict]:
        """
        Parse les erreurs depuis le résultat d'exécution du code.

        Tente d'abord le parsing JSON structuré (marqueur __AUDIT_JSON__).
        Si absent ou invalide, fallback sur l'ancien parsing texte.

        Args:
            execution_result: Sortie de l'exécution du code Python

        Returns:
            Liste des erreurs trouvées avec leurs détails
        """
        errors = []
        if not execution_result:
            return errors

        # Détecter les crashs du code généré par Gemini
        if 'Traceback' in execution_result:
            logger.error("💥 Crash sandbox Gemini :\n%s", execution_result)
            errors.append({
                "type": "code_execution_error",
                "description": "Le code de vérification a crashé pendant l'exécution",
                "severity": "high"
            })
            return errors

        # Tenter le parsing JSON structuré
        json_errors = self._parse_json_output(execution_result)
        if json_errors is not None:
            return json_errors

        # Fallback : parsing texte (ancien format)
        return self._parse_text_output(execution_result)

    def _parse_json_output(self, execution_result: str) -> Optional[list[dict]]:
        """
        Parse la sortie JSON structurée depuis le marqueur __AUDIT_JSON__.

        Returns:
            Liste d'erreurs si le JSON est trouvé et valide, None sinon (fallback).
        """
        marker = "__AUDIT_JSON__"
        if marker not in execution_result:
            return None

        try:
            json_str = execution_result.split(marker, 1)[1].strip()
            data = json.loads(json_str)
        except (json.JSONDecodeError, IndexError):
            return None

        errors = []

        # Vérifications FAIL
        for v in data.get("verifications", []):
            if v.get("statut", "").upper() == "FAIL":
                attendu = v.get("attendu")
                affiche = v.get("affiche")

                # Garde-fou : inversion de signe = faux positif probable
                # Si signes opposés mais valeurs absolues proches (≤1),
                # le modèle a probablement fait une erreur de signe dans son code.
                if (
                    isinstance(attendu, (int, float))
                    and isinstance(affiche, (int, float))
                    and attendu * affiche < 0  # signes opposés
                    and abs(abs(attendu) - abs(affiche)) <= 1  # valeurs absolues proches
                ):
                    errors.append({
                        "type": "manual_review_required",
                        "description": (
                            f"{v.get('ligne', '?')} : inversion de signe probable "
                            f"(attendu {attendu}, affiché {affiche}, "
                            f"valeurs absolues cohérentes)"
                        ),
                        "severity": "info",
                    })
                    continue

                desc = (
                    f"{v.get('ligne', '?')} : attendu {v.get('attendu', '?')}, "
                    f"affiché {v.get('affiche', '?')}"
                )
                if v.get("ecart"):
                    desc += f" — {v['ecart']}"
                errors.append({
                    "type": "calculation_error",
                    "description": desc,
                    "severity": "high",
                })

        # Valeurs INFO : ne garder que les items pertinents
        # Filtrer les "hors perimetre" (lignes %, colonnes variation) — ce sont des logs, pas des anomalies
        for item in data.get("info", []):
            raison = item.get("raison", "")
            if "hors perimetre" in raison.lower() or "hors périmètre" in raison.lower():
                continue
            errors.append({
                "type": "manual_review_required",
                "description": f"{item.get('ligne', '?')} : {item.get('raison', 'à vérifier')}",
                "severity": "info",
            })

        return errors

    @staticmethod
    def _parse_text_output(execution_result: str) -> list[dict]:
        """
        Fallback : parse les erreurs depuis le format texte [VERIFICATION]/[INFO].
        Utilisé quand le modèle ne produit pas le marqueur JSON.
        """
        errors = []
        for line in execution_result.split('\n'):
            stripped = line.strip()
            if stripped.upper().startswith('[INFO]'):
                errors.append({
                    "type": "manual_review_required",
                    "description": stripped,
                    "severity": "info"
                })
            elif 'FAIL' in line.upper():
                errors.append({
                    "type": "calculation_error",
                    "description": stripped,
                    "severity": "high"
                })
        return errors

    def _generate_summary(self, response_text: str, errors: list[dict]) -> str:
        """
        Génère un résumé de l'audit.

        Args:
            response_text: Texte de réponse du modèle
            errors: Liste des erreurs trouvées

        Returns:
            Résumé formaté
        """
        hard_errors = [e for e in errors if e["severity"] == "high"]
        manual_reviews = [e for e in errors if e["severity"] == "info"]

        if not hard_errors and not manual_reviews:
            return "✅ Audit terminé - Aucune erreur de calcul détectée"

        parts = []
        if hard_errors:
            parts.append(f"{len(hard_errors)} erreur(s) de calcul détectée(s)")
        if manual_reviews:
            parts.append(f"{len(manual_reviews)} donnée(s) à vérifier manuellement")

        return "⚠️ Audit terminé - " + ", ".join(parts)


def audit_financial_table(table_markdown: str, table_id: str = "table_1") -> MathsAuditResult:
    """
    Fonction helper pour auditer un tableau sans instancier la classe.

    Args:
        table_markdown: Le tableau au format Markdown
        table_id: Identifiant du tableau

    Returns:
        MathsAuditResult
    """
    auditor = MathsAuditor()
    return auditor.audit_table(table_markdown, table_id)
