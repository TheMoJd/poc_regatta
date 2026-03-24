"""
Agent Cross-Slide Auditor - Vérifie la cohérence inter-pages d'un document financier.
Utilise Gemini Pro avec sortie structurée Pydantic (sans code execution).
Un seul appel API sur l'intégralité du markdown issu de l'OCR.
"""

import json
import logging
import os
import random
import time
from dataclasses import dataclass
from typing import List, Optional

from pydantic import BaseModel, Field

from google import genai
from google.genai.types import GenerateContentConfig

from src.prompts.cross_slide_auditor_prompt import (
    CROSS_SLIDE_AUDITOR_SYSTEM_PROMPT,
    CROSS_SLIDE_AUDITOR_USER_PROMPT_TEMPLATE,
)

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
# Modèles Pydantic — schéma de sortie structurée
# ──────────────────────────────────────────────

class Incoherence(BaseModel):
    description: str = Field(
        description="Resume court de l'incoherence (1 phrase, < 120 caracteres)",
        max_length=150,
    )
    pages: List[int] = Field(
        description="Numéros des pages concernées"
    )
    details: str = Field(
        description="Valeurs factuelles comparees (ex: 'Page 1: 344 k€, Page 5: 569 k€')"
    )


class CrossSlideAuditResponse(BaseModel):
    incoherences: List[Incoherence] = Field(
        description="Liste des incohérences détectées entre les pages du document"
    )


# ──────────────────────────────────────────────
# Dataclass résultat (format interne unifié)
# ──────────────────────────────────────────────

@dataclass
class CrossSlideAuditResult:
    """Résultat de l'audit cross-slide d'un document."""
    document_id: str
    findings: list[dict]    # {type, description, severity} — format unifié
    summary: str
    raw_response: str


# ──────────────────────────────────────────────
# Agent
# ──────────────────────────────────────────────

class CrossSlideAuditor:
    """
    Agent responsable de la vérification de cohérence inter-pages.
    Envoie l'intégralité du markdown du document en un seul appel API
    et détecte les incohérences entre pages/slides.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY non trouvée dans l'environnement")

        self.client = genai.Client(api_key=self.api_key)
        self.model_id = "gemini-2.5-pro"

    def audit_document(
        self, full_markdown: str, document_id: str = "document", max_retries: int = 4
    ) -> CrossSlideAuditResult:
        """
        Audite la cohérence inter-pages d'un document complet.

        Args:
            full_markdown: Markdown complet du document (toutes les pages)
            document_id: Identifiant du document pour le tracking
            max_retries: Nombre de retries en cas d'erreur API

        Returns:
            CrossSlideAuditResult avec les findings et le résumé
        """
        # Guard : prompt vide → résultat vide (permet de déployer sans prompt)
        if not CROSS_SLIDE_AUDITOR_SYSTEM_PROMPT.strip():
            logger.warning("Prompt cross-slide vide — audit skippé pour %s", document_id)
            return CrossSlideAuditResult(
                document_id=document_id,
                findings=[],
                summary="⏭️ Audit cross-slide non configuré (prompt vide)",
                raw_response="",
            )

        user_prompt = CROSS_SLIDE_AUDITOR_USER_PROMPT_TEMPLATE.format(
            full_markdown=full_markdown
        )

        for attempt in range(1 + max_retries):
            if attempt > 0:
                base_wait = min(2 ** attempt, 30)  # 2s, 4s, 8s, 16s, 30s
                jitter = random.uniform(0, base_wait * 0.5)
                wait = base_wait + jitter
                logger.warning("🔄 Retry %d/%d pour %s (attente %.1fs)", attempt, max_retries, document_id, wait)
                time.sleep(wait)

            try:
                response = self.client.models.generate_content(
                    model=self.model_id,
                    contents=user_prompt,
                    config=GenerateContentConfig(
                        system_instruction=CROSS_SLIDE_AUDITOR_SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        response_json_schema=CrossSlideAuditResponse.model_json_schema(),
                        temperature=0.1,
                    ),
                )

                raw_text = response.text or ""
                findings = self._parse_response(raw_text)
                summary = self._generate_summary(findings)

                return CrossSlideAuditResult(
                    document_id=document_id,
                    findings=findings,
                    summary=summary,
                    raw_response=raw_text,
                )
            except Exception as api_err:
                logger.warning("🌐 Erreur API Gemini sur %s : %s", document_id, api_err)
                if attempt >= max_retries:
                    raise

        raise RuntimeError(f"Échec audit cross-slide sur {document_id}")

    def _parse_response(self, raw_json: str) -> list[dict]:
        """
        Parse la réponse JSON structurée et convertit en findings unifiés.

        Args:
            raw_json: Réponse JSON brute de Gemini

        Returns:
            Liste de findings au format {type, description, severity}
        """
        if not raw_json or not raw_json.strip():
            return []

        try:
            parsed = CrossSlideAuditResponse.model_validate_json(raw_json)
        except Exception as e:
            logger.error("Erreur parsing réponse cross-slide: %s", e)
            return [{
                "type": "parse_error",
                "description": f"Réponse Gemini non parsable: {e}",
                "severity": "high",
            }]

        return self._convert_to_findings(parsed)

    @staticmethod
    def _convert_to_findings(parsed: CrossSlideAuditResponse) -> list[dict]:
        """
        Convertit la réponse Pydantic en findings unifiés.
        Toutes les incohérences ont la même severity — c'est l'utilisateur qui juge.
        """
        findings = []
        for inc in parsed.incoherences:
            pages_str = ", ".join(str(p) for p in inc.pages)
            findings.append({
                "type": "cross_reference",
                "description": f"{inc.description} (pages {pages_str}) — {inc.details}",
                "severity": "medium",
                "pages": inc.pages,
            })
        return findings

    @staticmethod
    def _generate_summary(findings: list[dict]) -> str:
        """Génère un résumé de l'audit cross-slide."""
        cross_refs = [f for f in findings if f["type"] == "cross_reference"]
        errors = [f for f in findings if f["type"] == "parse_error"]

        if errors:
            return "❌ Audit cross-slide échoué (erreur de parsing)"
        if not cross_refs:
            return "✅ Audit cross-slide terminé — Aucune incohérence détectée"

        return f"⚠️ Audit cross-slide terminé — {len(cross_refs)} incohérence(s) détectée(s)"
