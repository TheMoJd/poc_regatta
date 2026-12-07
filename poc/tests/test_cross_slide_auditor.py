"""
Tests pytest pour l'agent CrossSlideAuditor.

3 classes de tests :
1. TestPydanticSchema    - valide les modèles Pydantic
2. TestConvertToFindings - teste la conversion vers le format unifié
3. TestAuditDocument     - teste audit_document() avec Gemini mocké
"""

import json
import os
from unittest.mock import MagicMock, patch

import pytest

from tests.conftest import build_gemini_text_response

# ──────────────────────────────────────────────
# Helper : créer un CrossSlideAuditor pour les tests
# ──────────────────────────────────────────────


@pytest.fixture
def auditor_instance():
    """Crée un CrossSlideAuditor minimal pour tester les méthodes internes."""
    with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
        with patch("src.agents.cross_checker.genai.Client"):
            from src.agents.cross_checker import CrossSlideAuditor

            return CrossSlideAuditor(api_key="test-key")


@pytest.fixture
def mock_cross_slide_auditor():
    """Crée un CrossSlideAuditor avec client Gemini mocké."""
    with patch.dict(os.environ, {"GEMINI_API_KEY": "test-fake-key"}):
        with patch("src.agents.cross_checker.genai.Client") as MockClientClass:
            mock_client_instance = MagicMock()
            MockClientClass.return_value = mock_client_instance

            from src.agents.cross_checker import CrossSlideAuditor

            auditor = CrossSlideAuditor(api_key="test-fake-key")

            yield auditor, mock_client_instance


# ══════════════════════════════════════════════
# CLASSE 1 : Modèles Pydantic
# ══════════════════════════════════════════════


class TestPydanticSchema:
    """Vérifie que les modèles Pydantic génèrent un schéma JSON valide."""

    def test_schema_generation(self):
        from src.agents.cross_checker import CrossSlideAuditResponse

        schema = CrossSlideAuditResponse.model_json_schema()
        assert "properties" in schema
        assert "incoherences" in schema["properties"]

    def test_parse_valid_json(self):
        from src.agents.cross_checker import CrossSlideAuditResponse

        data = {
            "incoherences": [
                {
                    "description": "EBITDA différent entre pages",
                    "pages": [1, 2],
                    "details": "Page 1: 136k€, Page 2: 140k€",
                }
            ]
        }
        parsed = CrossSlideAuditResponse.model_validate(data)
        assert len(parsed.incoherences) == 1
        assert parsed.incoherences[0].pages == [1, 2]

    def test_parse_empty_incoherences(self):
        from src.agents.cross_checker import CrossSlideAuditResponse

        parsed = CrossSlideAuditResponse.model_validate({"incoherences": []})
        assert len(parsed.incoherences) == 0


# ══════════════════════════════════════════════
# CLASSE 2 : Conversion findings
# ══════════════════════════════════════════════


class TestConvertToFindings:
    """Teste _convert_to_findings et _parse_response."""

    def test_incoherence_becomes_finding(self, auditor_instance):
        raw_json = json.dumps(
            {
                "incoherences": [
                    {
                        "description": "EBITDA incohérent",
                        "pages": [1, 2],
                        "details": "Page 1: 136, Page 2: 140",
                    }
                ]
            }
        )
        findings = auditor_instance._parse_response(raw_json)
        assert len(findings) == 1
        assert findings[0]["type"] == "cross_reference"
        assert findings[0]["severity"] == "medium"
        assert [1, 2] == findings[0]["pages"]
        assert "EBITDA incohérent" in findings[0]["description"]

    def test_no_incoherence_empty_findings(self, auditor_instance):
        raw_json = json.dumps({"incoherences": []})
        findings = auditor_instance._parse_response(raw_json)
        assert findings == []

    def test_multiple_incoherences(self, auditor_instance):
        raw_json = json.dumps(
            {
                "incoherences": [
                    {"description": "Inc 1", "pages": [1, 2], "details": "d1"},
                    {"description": "Inc 2", "pages": [1, 3], "details": "d2"},
                    {"description": "Inc 3", "pages": [2, 4], "details": "d3"},
                ]
            }
        )
        findings = auditor_instance._parse_response(raw_json)
        assert len(findings) == 3

    def test_invalid_json_returns_parse_error(self, auditor_instance):
        findings = auditor_instance._parse_response("not valid json {{{")
        assert len(findings) == 1
        assert findings[0]["type"] == "parse_error"
        assert findings[0]["severity"] == "high"

    def test_empty_response_returns_empty(self, auditor_instance):
        findings = auditor_instance._parse_response("")
        assert findings == []

    def test_none_response_returns_empty(self, auditor_instance):
        findings = auditor_instance._parse_response(None)
        assert findings == []


# ══════════════════════════════════════════════
# CLASSE 3 : audit_document avec mock
# ══════════════════════════════════════════════


class TestAuditDocument:
    """Teste audit_document() avec le client Gemini mocké."""

    def test_empty_prompt_returns_empty_result(self, mock_cross_slide_auditor):
        """Quand le prompt est vide, l'agent retourne un résultat vide sans appeler l'API."""
        auditor, mock_client = mock_cross_slide_auditor

        with patch("src.agents.cross_checker.CROSS_SLIDE_AUDITOR_SYSTEM_PROMPT", ""):
            result = auditor.audit_document("## Page 1\nContenu", "test_doc")

        assert result.document_id == "test_doc"
        assert result.findings == []
        assert "non configuré" in result.summary or "vide" in result.summary
        # L'API ne doit pas avoir été appelée
        mock_client.models.generate_content.assert_not_called()

    def test_audit_with_incoherences(self, mock_cross_slide_auditor):
        """Quand le prompt est rempli et l'API retourne des incohérences."""
        auditor, mock_client = mock_cross_slide_auditor

        # Simuler un prompt non-vide
        with patch(
            "src.agents.cross_checker.CROSS_SLIDE_AUDITOR_SYSTEM_PROMPT", "Tu es un auditeur."
        ):
            with patch(
                "src.agents.cross_checker.CROSS_SLIDE_AUDITOR_USER_PROMPT_TEMPLATE",
                "Analyse: {full_markdown}",
            ):
                mock_response = build_gemini_text_response(
                    json.dumps(
                        {
                            "incoherences": [
                                {
                                    "description": "EBITDA FY21 diffère",
                                    "pages": [1, 2],
                                    "details": "Page 1: 136k€, Page 2: 140k€",
                                }
                            ]
                        }
                    )
                )
                mock_client.models.generate_content.return_value = mock_response

                result = auditor.audit_document("## Page 1\n...", "test_doc")

        assert len(result.findings) == 1
        assert result.findings[0]["type"] == "cross_reference"
        assert "EBITDA" in result.findings[0]["description"]

    def test_audit_no_incoherences(self, mock_cross_slide_auditor):
        """Quand l'API retourne zéro incohérence."""
        auditor, mock_client = mock_cross_slide_auditor

        with patch(
            "src.agents.cross_checker.CROSS_SLIDE_AUDITOR_SYSTEM_PROMPT", "Tu es un auditeur."
        ):
            with patch(
                "src.agents.cross_checker.CROSS_SLIDE_AUDITOR_USER_PROMPT_TEMPLATE",
                "Analyse: {full_markdown}",
            ):
                mock_response = build_gemini_text_response(json.dumps({"incoherences": []}))
                mock_client.models.generate_content.return_value = mock_response

                result = auditor.audit_document("## Page 1\n...", "test_doc")

        assert result.findings == []
        assert "Aucune" in result.summary


# ══════════════════════════════════════════════
# CLASSE 4 : Summary
# ══════════════════════════════════════════════


class TestGenerateSummary:
    """Teste _generate_summary."""

    def test_no_findings(self, auditor_instance):
        summary = auditor_instance._generate_summary([])
        assert "Aucune" in summary

    def test_with_findings(self, auditor_instance):
        findings = [
            {"type": "cross_reference", "description": "test", "severity": "medium"},
            {"type": "cross_reference", "description": "test2", "severity": "medium"},
        ]
        summary = auditor_instance._generate_summary(findings)
        assert "2" in summary
        assert "incohérence" in summary

    def test_parse_error(self, auditor_instance):
        findings = [{"type": "parse_error", "description": "err", "severity": "high"}]
        summary = auditor_instance._generate_summary(findings)
        assert "échoué" in summary
