"""
Agent Maths Auditor - Vérifie les calculs dans les tableaux financiers.
Utilise Gemini 3 Pro avec Code Execution pour générer et exécuter du code Python.
"""

import json
import logging
import os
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

    def audit_table(
        self, table_markdown: str, table_id: str = "table_1", max_retries: int = 2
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
        user_prompt = MATHS_AUDITOR_USER_PROMPT_TEMPLATE.format(
            table_markdown=table_markdown
        )

        for attempt in range(1 + max_retries):
            if attempt > 0:
                logger.warning("🔄 Retry %d/%d pour %s", attempt, max_retries, table_id)

            response = self.client.models.generate_content(
                model=self.model_id,
                contents=user_prompt,
                config=GenerateContentConfig(
                    system_instruction=MATHS_AUDITOR_SYSTEM_PROMPT,
                    tools=[self.code_execution_tool],
                    temperature=0,
                ),
            )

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

            # Si pas de crash sandbox, on retourne le résultat
            is_crash = any(e.get("type") == "code_execution_error" for e in errors_found)
            if not is_crash:
                break

            # Crash détecté : on retente sauf si c'est le dernier essai
            if attempt < max_retries:
                logger.warning("💥 Crash sandbox sur %s, nouvelle tentative...", table_id)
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

        # Valeurs INFO (n.a.)
        for item in data.get("info", []):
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
