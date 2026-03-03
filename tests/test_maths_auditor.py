"""
Tests pytest pour l'agent MathsAuditor.

4 classes de tests :
1. TestParseErrors    - teste _parse_errors() directement
2. TestGenerateSummary - teste _generate_summary() directement
3. TestAuditTable     - teste audit_table() avec Gemini mocke
4. TestEdgeCases      - cas limites et gestion d'erreurs
"""

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from tests.conftest import build_gemini_response, MOCK_RESPONSES


# ──────────────────────────────────────────────
# Helper : creer un MathsAuditor pour les tests de methodes internes
# ──────────────────────────────────────────────

@pytest.fixture
def auditor_instance():
    """Cree un MathsAuditor minimal pour tester _parse_errors / _generate_summary."""
    with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
        with patch("src.agents.maths_auditor.genai.Client"):
            from src.agents.maths_auditor import MathsAuditor
            return MathsAuditor(api_key="test-key")


# ══════════════════════════════════════════════
# CLASSE 1 : Test _parse_errors()
# ══════════════════════════════════════════════

class TestParseErrors:
    """Teste la methode _parse_errors() avec des chaines connues."""

    def test_no_errors_returns_empty_list(self, auditor_instance):
        """Quand la sortie ne contient que des PASS, aucune erreur."""
        output = (
            "[VERIFICATION] Revenue FY22: 1500 vs 1500 -> PASS\n"
            "[VERIFICATION] Revenue FY23: 2000 vs 2000 -> PASS\n"
        )
        errors = auditor_instance._parse_errors(output)
        assert errors == []

    def test_single_fail_detected(self, auditor_instance):
        """Une ligne FAIL doit produire exactement un dict d'erreur."""
        output = (
            "[VERIFICATION] Revenue FY22: PASS\n"
            "[VERIFICATION] Revenue FY23: 2000 vs 2100 -> FAIL - Ecart de 100\n"
        )
        errors = auditor_instance._parse_errors(output)
        assert len(errors) == 1
        assert errors[0]["type"] == "calculation_error"
        assert errors[0]["severity"] == "high"
        assert "FAIL" in errors[0]["description"]

    def test_multiple_fails_detected(self, auditor_instance):
        """Plusieurs lignes FAIL doivent produire autant de dicts."""
        output = (
            "[VERIFICATION] Revenue FY23: FAIL - Ecart de 100\n"
            "[VERIFICATION] COGS FY23: PASS\n"
            "[VERIFICATION] Marge %: FAIL - Ecart de 6pp\n"
        )
        errors = auditor_instance._parse_errors(output)
        assert len(errors) == 2

    def test_none_input_returns_empty(self, auditor_instance):
        """None en entree doit retourner une liste vide."""
        errors = auditor_instance._parse_errors(None)
        assert errors == []

    def test_empty_string_returns_empty(self, auditor_instance):
        """Chaine vide doit retourner une liste vide."""
        errors = auditor_instance._parse_errors("")
        assert errors == []

    def test_case_insensitive_fail(self, auditor_instance):
        """La detection de FAIL doit etre insensible a la casse."""
        output = "Some line with fail in lowercase\n"
        errors = auditor_instance._parse_errors(output)
        assert len(errors) == 1

    def test_traceback_detected_as_error(self, auditor_instance):
        """Un Traceback dans la sortie doit etre detecte comme erreur."""
        output = "Traceback (most recent call last):\n  TypeError: unsupported operand"
        errors = auditor_instance._parse_errors(output)
        assert len(errors) == 1
        assert errors[0]["type"] == "code_execution_error"
        assert errors[0]["severity"] == "high"

    def test_info_line_detected_as_manual_review(self, auditor_instance):
        """Une ligne [INFO] doit etre detectee comme manual_review_required."""
        output = "[INFO] Ligne Impots n.a. — a verifier manuellement"
        errors = auditor_instance._parse_errors(output)
        assert len(errors) == 1
        assert errors[0]["type"] == "manual_review_required"
        assert errors[0]["severity"] == "info"

    def test_info_not_counted_as_fail(self, auditor_instance):
        """Une ligne [INFO] ne doit pas etre comptee comme erreur de calcul."""
        output = "[INFO] Impots : valeur n.a.\n[VERIFICATION] Revenue: PASS\n"
        errors = auditor_instance._parse_errors(output)
        hard_errors = [e for e in errors if e["severity"] == "high"]
        assert len(hard_errors) == 0
        assert len(errors) == 1
        assert errors[0]["type"] == "manual_review_required"

    @pytest.mark.parametrize("fail_line,expected_description", [
        (
            "[VERIFICATION] Revenue FY23: FAIL - Ecart de 100",
            "[VERIFICATION] Revenue FY23: FAIL - Ecart de 100",
        ),
        (
            "  FAIL: Marge brute incorrecte  ",
            "FAIL: Marge brute incorrecte",
        ),
    ])
    def test_error_description_content(
        self, auditor_instance, fail_line, expected_description
    ):
        """La description de l'erreur doit etre la ligne strippee."""
        errors = auditor_instance._parse_errors(fail_line)
        assert len(errors) == 1
        assert errors[0]["description"] == expected_description


# ══════════════════════════════════════════════
# CLASSE 2 : Test _generate_summary()
# ══════════════════════════════════════════════

class TestGenerateSummary:
    """Teste la methode _generate_summary()."""

    def test_no_errors_summary(self, auditor_instance):
        """Sans erreurs, le summary doit indiquer le succes."""
        summary = auditor_instance._generate_summary("some text", [])
        assert "Aucune erreur" in summary

    def test_one_error_summary(self, auditor_instance):
        """Avec une erreur, le summary doit indiquer 1 erreur."""
        errors = [{"type": "calculation_error", "description": "fail", "severity": "high"}]
        summary = auditor_instance._generate_summary("some text", errors)
        assert "1 erreur(s)" in summary

    def test_multiple_errors_summary(self, auditor_instance):
        """Avec N erreurs, le summary doit indiquer N erreurs."""
        errors = [
            {"type": "calculation_error", "description": f"fail {i}", "severity": "high"}
            for i in range(3)
        ]
        summary = auditor_instance._generate_summary("some text", errors)
        assert "3 erreur(s)" in summary

    @pytest.mark.parametrize("error_count", [1, 2, 5, 10])
    def test_error_count_in_summary(self, auditor_instance, error_count):
        """Le summary doit toujours refleter le nombre exact d'erreurs."""
        errors = [
            {"type": "calculation_error", "description": f"fail {i}", "severity": "high"}
            for i in range(error_count)
        ]
        summary = auditor_instance._generate_summary("text", errors)
        assert f"{error_count} erreur(s)" in summary

    def test_manual_review_only_in_summary(self, auditor_instance):
        """Avec seulement des revues manuelles, le summary doit le signaler sans 'Aucune erreur'."""
        errors = [{"type": "manual_review_required", "description": "[INFO] n.a.", "severity": "info"}]
        summary = auditor_instance._generate_summary("some text", errors)
        assert "vérifier manuellement" in summary
        assert "Aucune erreur" not in summary


# ══════════════════════════════════════════════
# CLASSE 3 : Test audit_table() avec Gemini mocke
# ══════════════════════════════════════════════

class TestAuditTable:
    """Tests d'integration du pipeline complet avec API Gemini mockee."""

    def test_correct_table_no_errors(
        self, mock_auditor, pl_correct_md, mock_gemini_response_correct
    ):
        """Un P&L correct ne doit produire aucune erreur."""
        auditor, mock_client = mock_auditor
        mock_client.models.generate_content.return_value = mock_gemini_response_correct

        result = auditor.audit_table(pl_correct_md, table_id="test_correct")

        assert result.table_id == "test_correct"
        assert result.errors_found == []
        assert "Aucune erreur" in result.summary
        assert result.executable_code is not None
        assert result.execution_result is not None
        assert result.raw_response is not None

    def test_sum_error_detected(
        self, mock_auditor, pl_sum_error_md, mock_gemini_response_sum_error
    ):
        """Un P&L avec erreur de somme doit produire au moins 1 erreur."""
        auditor, mock_client = mock_auditor
        mock_client.models.generate_content.return_value = mock_gemini_response_sum_error

        result = auditor.audit_table(pl_sum_error_md, table_id="test_sum_error")

        assert result.table_id == "test_sum_error"
        assert len(result.errors_found) >= 1
        assert "erreur(s)" in result.summary
        assert any("FAIL" in e["description"] for e in result.errors_found)

    def test_percentage_error_detected(
        self, mock_auditor, pl_percentage_error_md, mock_gemini_response_pct_error
    ):
        """Un P&L avec erreur de % doit produire au moins 1 erreur."""
        auditor, mock_client = mock_auditor
        mock_client.models.generate_content.return_value = mock_gemini_response_pct_error

        result = auditor.audit_table(pl_percentage_error_md, table_id="test_pct")

        assert len(result.errors_found) >= 1
        assert "erreur(s)" in result.summary

    def test_multiple_errors_detected(
        self, mock_auditor, pl_multiple_errors_md, mock_gemini_response_multiple
    ):
        """Un P&L avec plusieurs erreurs doit toutes les detecter."""
        auditor, mock_client = mock_auditor
        mock_client.models.generate_content.return_value = mock_gemini_response_multiple

        result = auditor.audit_table(pl_multiple_errors_md, table_id="test_multi")

        assert len(result.errors_found) >= 2
        assert "erreur(s)" in result.summary

    def test_result_dataclass_fields(
        self, mock_auditor, pl_correct_md, mock_gemini_response_correct
    ):
        """Verifie que MathsAuditResult a tous les champs attendus."""
        auditor, mock_client = mock_auditor
        mock_client.models.generate_content.return_value = mock_gemini_response_correct

        result = auditor.audit_table(pl_correct_md, table_id="fields_test")

        assert isinstance(result.table_id, str)
        assert isinstance(result.summary, str)
        assert isinstance(result.errors_found, list)
        assert isinstance(result.raw_response, str)

    def test_api_called_with_correct_model(
        self, mock_auditor, pl_correct_md, mock_gemini_response_correct
    ):
        """Verifie que l'API est appelee avec le bon nom de modele."""
        auditor, mock_client = mock_auditor
        mock_client.models.generate_content.return_value = mock_gemini_response_correct

        auditor.audit_table(pl_correct_md)

        mock_client.models.generate_content.assert_called_once()
        call_kwargs = mock_client.models.generate_content.call_args
        assert call_kwargs.kwargs["model"] == "gemini-2.5-flash"

    def test_table_markdown_in_prompt(
        self, mock_auditor, pl_correct_md, mock_gemini_response_correct
    ):
        """Verifie que le markdown du tableau est inclus dans le prompt."""
        auditor, mock_client = mock_auditor
        mock_client.models.generate_content.return_value = mock_gemini_response_correct

        auditor.audit_table(pl_correct_md)

        call_args = mock_client.models.generate_content.call_args
        prompt = call_args.kwargs["contents"]
        assert "Projet Alpha" in prompt

    def test_default_table_id(
        self, mock_auditor, pl_correct_md, mock_gemini_response_correct
    ):
        """Sans table_id specifie, la valeur par defaut est 'table_1'."""
        auditor, mock_client = mock_auditor
        mock_client.models.generate_content.return_value = mock_gemini_response_correct

        result = auditor.audit_table(pl_correct_md)

        assert result.table_id == "table_1"

    @pytest.mark.parametrize("fixture_name,expected_has_errors", [
        ("pl_correct", False),
        ("pl_sum_error", True),
        ("pl_percentage_error", True),
        ("pl_multiple_errors", True),
    ])
    def test_parametrized_error_detection(
        self, mock_auditor, fixture_name, expected_has_errors
    ):
        """Test parametrise couvrant les 4 fixtures."""
        auditor, mock_client = mock_auditor
        mock_client.models.generate_content.return_value = MOCK_RESPONSES[fixture_name]

        md_content = (
            Path(__file__).parent / "fixtures" / f"{fixture_name}.md"
        ).read_text(encoding="utf-8")

        result = auditor.audit_table(md_content, table_id=fixture_name)

        if expected_has_errors:
            assert len(result.errors_found) > 0
            assert "erreur(s)" in result.summary
        else:
            assert len(result.errors_found) == 0
            assert "Aucune erreur" in result.summary


# ══════════════════════════════════════════════
# CLASSE 4 : Cas limites
# ══════════════════════════════════════════════

class TestEdgeCases:
    """Cas limites et gestion d'erreurs."""

    def test_no_candidates_in_response(self, mock_auditor, pl_correct_md):
        """Quand la reponse n'a pas de candidates, code et result sont None."""
        auditor, mock_client = mock_auditor

        mock_response = MagicMock()
        mock_response.candidates = []
        mock_response.text = "No output"
        mock_response.executable_code = None
        mock_response.code_execution_result = None

        mock_client.models.generate_content.return_value = mock_response

        result = auditor.audit_table(pl_correct_md)

        assert result.executable_code is None
        assert result.execution_result is None

    def test_missing_api_key_raises(self):
        """MathsAuditor doit lever ValueError si pas de cle API."""
        with patch.dict(os.environ, {}, clear=True):
            from src.agents.maths_auditor import MathsAuditor
            with pytest.raises(ValueError, match="GEMINI_API_KEY"):
                MathsAuditor()
