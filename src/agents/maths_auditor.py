"""
Agent Maths Auditor - Vérifie les calculs dans les tableaux financiers.
Utilise Gemini 3 Pro avec Code Execution pour générer et exécuter du code Python.
"""

import os
from dataclasses import dataclass
from typing import Optional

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
        self.model_id = "gemini-2.5-flash"  # Modèle compatible avec code execution

        # Configuration du tool Code Execution
        self.code_execution_tool = Tool(code_execution=ToolCodeExecution())

    def audit_table(self, table_markdown: str, table_id: str = "table_1") -> MathsAuditResult:
        """
        Audite un tableau financier en générant et exécutant du code Python.

        Args:
            table_markdown: Le tableau au format Markdown
            table_id: Identifiant du tableau pour le tracking

        Returns:
            MathsAuditResult avec le code généré, résultats et erreurs trouvées
        """
        # Construire le prompt complet avec system prompt inclus
        full_prompt = f"""{MATHS_AUDITOR_SYSTEM_PROMPT}

{MATHS_AUDITOR_USER_PROMPT_TEMPLATE.format(table_markdown=table_markdown)}"""

        # Appel API avec Code Execution (format simplifié)
        response = self.client.models.generate_content(
            model=self.model_id,
            contents=full_prompt,
            config=GenerateContentConfig(
                tools=[self.code_execution_tool],
                temperature=0,  # Déterministe pour les calculs
            ),
        )

        # Extraire le code exécuté et les résultats depuis les parts
        executable_code = None
        execution_result = None

        # Parcourir les parts de la réponse pour trouver le code et le résultat
        if hasattr(response, 'candidates') and response.candidates:
            for candidate in response.candidates:
                if hasattr(candidate, 'content') and candidate.content:
                    for part in candidate.content.parts:
                        # Chercher le code exécutable
                        if hasattr(part, 'executable_code') and part.executable_code:
                            executable_code = part.executable_code.code
                        # Chercher le résultat d'exécution
                        if hasattr(part, 'code_execution_result') and part.code_execution_result:
                            execution_result = part.code_execution_result.output

        # Si pas trouvé via les parts, essayer les attributs directs
        if not executable_code:
            executable_code = getattr(response, 'executable_code', None)
        if not execution_result:
            execution_result = getattr(response, 'code_execution_result', None)

        # Parser les erreurs depuis le résultat OU depuis raw_response
        errors_found = self._parse_errors(execution_result or response.text)

        # Générer le résumé
        summary = self._generate_summary(response.text, errors_found)

        return MathsAuditResult(
            table_id=table_id,
            executable_code=executable_code,
            execution_result=execution_result,
            summary=summary,
            errors_found=errors_found,
            raw_response=response.text
        )

    def _parse_errors(self, execution_result: Optional[str]) -> list[dict]:
        """
        Parse les erreurs depuis le résultat d'exécution du code.

        Args:
            execution_result: Sortie de l'exécution du code Python

        Returns:
            Liste des erreurs trouvées avec leurs détails
        """
        errors = []
        if not execution_result:
            return errors

        lines = execution_result.split('\n')
        for line in lines:
            if 'FAIL' in line.upper():
                errors.append({
                    "type": "calculation_error",
                    "description": line.strip(),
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
        if not errors:
            return "✅ Audit terminé - Aucune erreur de calcul détectée"

        return f"⚠️ Audit terminé - {len(errors)} erreur(s) de calcul détectée(s)"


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
