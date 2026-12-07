"""
Tests pytest pour l'agent SemanticAuditor.

4 classes de tests :
1. TestParseResponseJson  - teste _parse_response_json() directement
2. TestGenerateSummary    - teste _generate_summary() directement
3. TestAuditPage          - teste audit_page() avec Gemini mocke
4. TestEdgeCases          - cas limites et gestion d'erreurs
"""

import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from tests.conftest import (
    SEMANTIC_MOCK_RESPONSES,
    build_gemini_text_response,
)

# ──────────────────────────────────────────────
# Helper : creer un SemanticAuditor pour les tests de methodes internes
# ──────────────────────────────────────────────


@pytest.fixture
def auditor_instance():
    """Cree un SemanticAuditor minimal pour tester les methodes internes."""
    with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
        with patch("src.agents.semantic_auditor.genai.Client"):
            from src.agents.semantic_auditor import SemanticAuditor

            return SemanticAuditor(api_key="test-key")


# ══════════════════════════════════════════════
# CLASSE 1 : Test _parse_response_json()
# ══════════════════════════════════════════════


class TestParseResponseJson:
    """Teste la methode _parse_response_json() avec des JSON connus."""

    def test_all_pass_returns_empty(self, auditor_instance):
        """Quand tout est PASS et pas de faute, aucun finding."""
        raw = json.dumps(
            {
                "coherence": [{"valeur_texte": "136k€", "tableau_valeur": "136", "statut": "PASS"}],
                "orthographe": [],
            }
        )
        findings = auditor_instance._parse_response_json(raw)
        assert findings == []

    def test_fail_detected(self, auditor_instance):
        """Un statut FAIL doit produire un finding coherence_error."""
        raw = json.dumps(
            {
                "coherence": [
                    {
                        "texte": "EBITDA 150k€",
                        "valeur_texte": "150k€",
                        "tableau_valeur": "136",
                        "tableau_ligne": "EBITDA",
                        "tableau_colonne": "FY21",
                        "statut": "FAIL",
                    }
                ],
                "orthographe": [],
            }
        )
        findings = auditor_instance._parse_response_json(raw)
        assert len(findings) == 1
        assert findings[0]["type"] == "coherence_error"
        assert findings[0]["severity"] == "high"
        assert "150k€" in findings[0]["description"]
        assert "136" in findings[0]["description"]

    def test_info_detected(self, auditor_instance):
        """Un statut INFO doit produire un finding coherence_unverifiable."""
        raw = json.dumps(
            {
                "coherence": [
                    {
                        "valeur_texte": "275k€",
                        "tableau_valeur": None,
                        "statut": "INFO",
                        "raison": "sous-detail absent",
                    }
                ],
                "orthographe": [],
            }
        )
        findings = auditor_instance._parse_response_json(raw)
        assert len(findings) == 1
        assert findings[0]["type"] == "coherence_unverifiable"
        assert findings[0]["severity"] == "info"

    def test_spelling_error_detected(self, auditor_instance):
        """Une faute d'orthographe doit produire un finding spelling_error."""
        raw = json.dumps(
            {
                "coherence": [],
                "orthographe": [
                    {
                        "extrait": "les vertures",
                        "correction": "les ouvertures",
                        "type": "faute",
                    }
                ],
            }
        )
        findings = auditor_instance._parse_response_json(raw)
        assert len(findings) == 1
        assert findings[0]["type"] == "spelling_error"
        assert findings[0]["severity"] == "high"
        assert "vertures" in findings[0]["description"]
        assert "ouvertures" in findings[0]["description"]

    def test_multiple_findings(self, auditor_instance):
        """Plusieurs findings de types differents doivent tous etre detectes."""
        raw = json.dumps(
            {
                "coherence": [
                    {
                        "valeur_texte": "150k€",
                        "tableau_valeur": "136",
                        "tableau_ligne": "EBITDA",
                        "tableau_colonne": "FY21",
                        "statut": "FAIL",
                    },
                    {
                        "valeur_texte": "275k€",
                        "tableau_valeur": None,
                        "statut": "INFO",
                        "raison": "absent",
                    },
                    {"valeur_texte": "2,896k€", "tableau_valeur": "2,896", "statut": "PASS"},
                ],
                "orthographe": [
                    {"extrait": "vertures", "correction": "ouvertures", "type": "faute"},
                ],
            }
        )
        findings = auditor_instance._parse_response_json(raw)
        # PASS est ignore, donc 3 findings: 1 FAIL + 1 INFO + 1 spelling
        assert len(findings) == 3
        types = [f["type"] for f in findings]
        assert "coherence_error" in types
        assert "coherence_unverifiable" in types
        assert "spelling_error" in types

    def test_empty_json_returns_empty(self, auditor_instance):
        """Un JSON avec des listes vides ne doit produire aucun finding."""
        raw = json.dumps({"coherence": [], "orthographe": []})
        findings = auditor_instance._parse_response_json(raw)
        assert findings == []

    def test_invalid_json_returns_parse_error(self, auditor_instance):
        """Un JSON invalide doit produire un finding parse_error."""
        raw = "ceci n'est pas du JSON {{"
        findings = auditor_instance._parse_response_json(raw)
        assert len(findings) == 1
        assert findings[0]["type"] == "parse_error"
        assert findings[0]["severity"] == "high"

    def test_none_input_returns_empty(self, auditor_instance):
        """None en entree doit retourner une liste vide."""
        findings = auditor_instance._parse_response_json(None)
        assert findings == []

    def test_empty_string_returns_empty(self, auditor_instance):
        """Chaine vide doit retourner une liste vide."""
        findings = auditor_instance._parse_response_json("")
        assert findings == []


# ══════════════════════════════════════════════
# CLASSE 2 : Test _generate_summary()
# ══════════════════════════════════════════════


class TestGenerateSummary:
    """Teste la methode _generate_summary()."""

    def test_no_findings_summary(self, auditor_instance):
        """Sans findings, le summary doit indiquer le succes."""
        summary = auditor_instance._generate_summary([])
        assert "Aucune anomalie" in summary

    def test_coherence_error_in_summary(self, auditor_instance):
        """Avec une incoherence, le summary doit l'indiquer."""
        findings = [{"type": "coherence_error", "description": "...", "severity": "high"}]
        summary = auditor_instance._generate_summary(findings)
        assert "1 incohérence(s)" in summary

    def test_spelling_error_in_summary(self, auditor_instance):
        """Avec une faute d'orthographe, le summary doit l'indiquer."""
        findings = [{"type": "spelling_error", "description": "...", "severity": "medium"}]
        summary = auditor_instance._generate_summary(findings)
        assert "1 faute(s)" in summary

    def test_mixed_findings_summary(self, auditor_instance):
        """Avec des findings mixtes, le summary doit tous les compter."""
        findings = [
            {"type": "coherence_error", "description": "...", "severity": "high"},
            {"type": "coherence_unverifiable", "description": "...", "severity": "info"},
            {"type": "spelling_error", "description": "...", "severity": "medium"},
        ]
        summary = auditor_instance._generate_summary(findings)
        assert "1 incohérence(s)" in summary
        assert "1 chiffre(s) non vérifiable(s)" in summary
        assert "1 faute(s)" in summary

    def test_unverifiable_only_summary(self, auditor_instance):
        """Avec seulement des chiffres non verifiables, pas de mention d'erreur."""
        findings = [{"type": "coherence_unverifiable", "description": "...", "severity": "info"}]
        summary = auditor_instance._generate_summary(findings)
        assert "non vérifiable" in summary
        assert "Aucune anomalie" not in summary


# ══════════════════════════════════════════════
# CLASSE 3 : Test audit_page() avec Gemini mocke
# ══════════════════════════════════════════════


class TestAuditPage:
    """Tests d'integration du pipeline complet avec API Gemini mockee."""

    def test_coherent_page_no_findings(
        self, mock_semantic_auditor, page_coherent_md, mock_semantic_response_coherent
    ):
        """Une page coherente ne doit produire aucun finding."""
        auditor, mock_client = mock_semantic_auditor
        mock_client.models.generate_content.return_value = mock_semantic_response_coherent

        result = auditor.audit_page(page_coherent_md, page_id="test_coherent")

        assert result.page_id == "test_coherent"
        assert result.findings == []
        assert "Aucune anomalie" in result.summary
        assert result.raw_response is not None

    def test_errors_detected(
        self, mock_semantic_auditor, page_semantic_errors_md, mock_semantic_response_errors
    ):
        """Une page avec erreurs doit produire les findings correspondants."""
        auditor, mock_client = mock_semantic_auditor
        mock_client.models.generate_content.return_value = mock_semantic_response_errors

        result = auditor.audit_page(page_semantic_errors_md, page_id="test_errors")

        assert result.page_id == "test_errors"
        # 1 FAIL + 1 INFO + 1 spelling = 3 findings
        assert len(result.findings) == 3
        types = [f["type"] for f in result.findings]
        assert "coherence_error" in types
        assert "coherence_unverifiable" in types
        assert "spelling_error" in types

    def test_result_dataclass_fields(
        self, mock_semantic_auditor, page_coherent_md, mock_semantic_response_coherent
    ):
        """Verifie que SemanticAuditResult a tous les champs attendus."""
        auditor, mock_client = mock_semantic_auditor
        mock_client.models.generate_content.return_value = mock_semantic_response_coherent

        result = auditor.audit_page(page_coherent_md, page_id="fields_test")

        assert isinstance(result.page_id, str)
        assert isinstance(result.findings, list)
        assert isinstance(result.summary, str)
        assert isinstance(result.raw_response, str)

    def test_api_called_with_correct_model(
        self, mock_semantic_auditor, page_coherent_md, mock_semantic_response_coherent
    ):
        """Verifie que l'API est appelee avec le bon modele."""
        auditor, mock_client = mock_semantic_auditor
        mock_client.models.generate_content.return_value = mock_semantic_response_coherent

        auditor.audit_page(page_coherent_md)

        mock_client.models.generate_content.assert_called_once()
        call_kwargs = mock_client.models.generate_content.call_args
        assert call_kwargs.kwargs["model"] == "gemini-3.1-flash-lite-preview"

    def test_page_markdown_in_prompt(
        self, mock_semantic_auditor, page_coherent_md, mock_semantic_response_coherent
    ):
        """Verifie que le markdown de la page est inclus dans le prompt."""
        auditor, mock_client = mock_semantic_auditor
        mock_client.models.generate_content.return_value = mock_semantic_response_coherent

        auditor.audit_page(page_coherent_md)

        call_args = mock_client.models.generate_content.call_args
        prompt = call_args.kwargs["contents"]
        assert "Projet Alpha" in prompt

    def test_default_page_id(
        self, mock_semantic_auditor, page_coherent_md, mock_semantic_response_coherent
    ):
        """Sans page_id specifie, la valeur par defaut est 'page_1'."""
        auditor, mock_client = mock_semantic_auditor
        mock_client.models.generate_content.return_value = mock_semantic_response_coherent

        result = auditor.audit_page(page_coherent_md)

        assert result.page_id == "page_1"

    @pytest.mark.parametrize(
        "fixture_name,expected_has_findings",
        [
            ("page_coherent", False),
            ("page_semantic_errors", True),
        ],
    )
    def test_parametrized_finding_detection(
        self, mock_semantic_auditor, fixture_name, expected_has_findings
    ):
        """Test parametrise couvrant les 2 fixtures."""
        auditor, mock_client = mock_semantic_auditor
        mock_client.models.generate_content.return_value = SEMANTIC_MOCK_RESPONSES[fixture_name]

        md_content = (Path(__file__).parent / "fixtures" / f"{fixture_name}.md").read_text(
            encoding="utf-8"
        )

        result = auditor.audit_page(md_content, page_id=fixture_name)

        if expected_has_findings:
            assert len(result.findings) > 0
        else:
            assert len(result.findings) == 0
            assert "Aucune anomalie" in result.summary


# ══════════════════════════════════════════════
# CLASSE 4 : Cas limites
# ══════════════════════════════════════════════


class TestEdgeCases:
    """Cas limites et gestion d'erreurs."""

    def test_gemini_returns_invalid_json(self, mock_semantic_auditor, page_coherent_md):
        """Quand Gemini retourne du JSON invalide, on obtient un parse_error."""
        auditor, mock_client = mock_semantic_auditor

        mock_response = build_gemini_text_response("pas du json {{")
        mock_client.models.generate_content.return_value = mock_response

        result = auditor.audit_page(page_coherent_md)

        assert len(result.findings) == 1
        assert result.findings[0]["type"] == "parse_error"

    def test_missing_api_key_raises(self):
        """SemanticAuditor doit lever ValueError si pas de cle API."""
        with patch.dict(os.environ, {}, clear=True):
            from src.agents.semantic_auditor import SemanticAuditor

            with pytest.raises(ValueError, match="GEMINI_API_KEY"):
                SemanticAuditor()
