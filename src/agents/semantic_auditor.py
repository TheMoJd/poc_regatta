"""
Agent Semantic Auditor - Vérifie la cohérence texte↔tableau et l'orthographe.
Utilise Gemini Flash Lite (sans code execution) pour l'analyse sémantique.
"""

import json
import logging
import os
import random
import time
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

from google import genai
from google.genai.types import GenerateContentConfig

from src.prompts.semantic_auditor_prompt import (
    SEMANTIC_AUDITOR_SYSTEM_PROMPT,
    SEMANTIC_AUDITOR_USER_PROMPT_TEMPLATE,
)


@dataclass
class SemanticAuditResult:
    """Résultat de l'audit sémantique d'une page."""
    page_id: str
    findings: list[dict]    # {type, description, severity} — format unifié
    summary: str
    raw_response: str


class SemanticAuditor:
    """
    Agent responsable de la vérification sémantique des documents financiers.
    Vérifie la cohérence texte↔tableau et détecte les fautes d'orthographe.
    Utilise Gemini Flash Lite sans code execution.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY non trouvée dans l'environnement")

        self.client = genai.Client(api_key=self.api_key)
        self.model_id = "gemini-2.5-flash"

    def audit_page(
        self, page_markdown: str, page_id: str = "page_1", max_retries: int = 4
    ) -> SemanticAuditResult:
        """
        Audite une page complète (texte narratif + tableaux).

        Args:
            page_markdown: Markdown complet de la page (texte + tableaux)
            page_id: Identifiant de la page pour le tracking
            max_retries: Nombre de retries en cas d'erreur API

        Returns:
            SemanticAuditResult avec les findings et le résumé
        """
        user_prompt = SEMANTIC_AUDITOR_USER_PROMPT_TEMPLATE.format(
            page_markdown=page_markdown
        )

        for attempt in range(1 + max_retries):
            if attempt > 0:
                base_wait = min(2 ** attempt, 30)  # 2s, 4s, 8s, 16s, 30s
                jitter = random.uniform(0, base_wait * 0.5)
                wait = base_wait + jitter
                logger.warning("🔄 Retry %d/%d pour %s (attente %.1fs)", attempt, max_retries, page_id, wait)
                time.sleep(wait)

            try:
                response = self.client.models.generate_content(
                    model=self.model_id,
                    contents=user_prompt,
                    config=GenerateContentConfig(
                        system_instruction=SEMANTIC_AUDITOR_SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        temperature=0.1,
                    ),
                )
                raw_text = response.text or ""
                findings = self._parse_response_json(raw_text)
                summary = self._generate_summary(findings)

                return SemanticAuditResult(
                    page_id=page_id,
                    findings=findings,
                    summary=summary,
                    raw_response=raw_text,
                )
            except Exception as api_err:
                logger.warning("🌐 Erreur API Gemini sur %s : %s", page_id, api_err)
                if attempt >= max_retries:
                    raise

        # Fallback (ne devrait pas arriver)
        raise RuntimeError(f"Échec audit sémantique sur {page_id}")

    def _parse_response_json(self, raw_json: str) -> list[dict]:
        """
        Parse le JSON de réponse Gemini et convertit en findings unifiés.

        Args:
            raw_json: Réponse JSON brute de Gemini

        Returns:
            Liste de findings au format {type, description, severity}
        """
        if not raw_json or not raw_json.strip():
            return []

        try:
            data = json.loads(raw_json)
        except (json.JSONDecodeError, TypeError):
            return [{
                "type": "parse_error",
                "description": "Réponse Gemini non parsable en JSON",
                "severity": "high",
            }]

        findings = []

        # Cohérence texte ↔ tableau
        for item in data.get("coherence", []):
            statut = item.get("statut", "").upper()
            if statut == "FAIL":
                desc = (
                    f"Incohérence texte↔tableau : "
                    f"texte cite \"{item.get('valeur_texte', '?')}\", "
                    f"tableau montre \"{item.get('tableau_valeur', '?')}\" "
                    f"(ligne: {item.get('tableau_ligne', '?')}, "
                    f"colonne: {item.get('tableau_colonne', '?')})"
                )
                findings.append({
                    "type": "coherence_error",
                    "description": desc,
                    "severity": "high",
                    "search_terms": [item.get("valeur_texte", "")],
                })
            elif statut == "INFO":
                desc = (
                    f"Chiffre non vérifiable : "
                    f"\"{item.get('valeur_texte', '?')}\" — "
                    f"{item.get('raison', 'absent du tableau')}"
                )
                findings.append({
                    "type": "coherence_unverifiable",
                    "description": desc,
                    "severity": "info",
                    "search_terms": [item.get("valeur_texte", "")],
                })
            # PASS → pas d'anomalie

        # Orthographe
        for item in data.get("orthographe", []):
            desc = (
                f"Faute d'orthographe : "
                f"\"{item.get('extrait', '?')}\" → "
                f"\"{item.get('correction', '?')}\""
            )
            findings.append({
                "type": "spelling_error",
                "description": desc,
                "severity": "high",
                "search_terms": [item.get("extrait", "")],
            })

        return findings

    def _generate_summary(self, findings: list[dict]) -> str:
        """
        Génère un résumé de l'audit sémantique.

        Args:
            findings: Liste des findings détectés

        Returns:
            Résumé formaté
        """
        coherence_errors = [f for f in findings if f["type"] == "coherence_error"]
        unverifiable = [f for f in findings if f["type"] == "coherence_unverifiable"]
        spelling = [f for f in findings if f["type"] == "spelling_error"]

        if not findings:
            return "✅ Audit sémantique terminé - Aucune anomalie détectée"

        parts = []
        if coherence_errors:
            parts.append(f"{len(coherence_errors)} incohérence(s) texte↔tableau")
        if unverifiable:
            parts.append(f"{len(unverifiable)} chiffre(s) non vérifiable(s)")
        if spelling:
            parts.append(f"{len(spelling)} faute(s) d'orthographe")

        return "⚠️ Audit sémantique terminé - " + ", ".join(parts)
