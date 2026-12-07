"""
Tests d'intégration du MathsAuditor avec la vraie API Gemini.

Ces tests appellent l'API réelle — ils sont lents et nécessitent GEMINI_API_KEY.

Usage:
    pytest -m integration -v                    # seulement les tests d'intégration
    pytest -m integration -v -s                 # avec les logs Gemini en live
    pytest tests/ -v                            # TOUS les tests (unit + integration)
"""

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

load_dotenv()


# Skip tous les tests si pas de clé API
pytestmark = pytest.mark.skipif(
    not os.getenv("GEMINI_API_KEY"),
    reason="GEMINI_API_KEY non définie — tests d'intégration ignorés",
)


@pytest.fixture(scope="module")
def auditor():
    """Instance MathsAuditor réutilisée pour tous les tests du module."""
    from src.agents.maths_auditor import MathsAuditor

    return MathsAuditor()


def load_fixture(name: str) -> str:
    return (Path(__file__).parent / "fixtures" / name).read_text(encoding="utf-8")


# ══════════════════════════════════════════════
# Tests d'intégration par fixture
# ══════════════════════════════════════════════


@pytest.mark.integration
def test_correct_table_has_no_errors(auditor):
    """pl_correct.md : aucune erreur ne doit être détectée."""
    result = auditor.audit_table(load_fixture("pl_correct.md"), table_id="pl_correct")

    assert result.execution_result is not None, "Gemini n'a pas exécuté de code"
    assert len(result.errors_found) == 0, (
        f"Faux positifs détectés ({len(result.errors_found)}) :\n"
        + "\n".join(e["description"] for e in result.errors_found)
    )


@pytest.mark.integration
def test_sum_error_is_detected(auditor):
    """pl_sum_error.md : Revenue FY23 = 2100 au lieu de 2000 doit être détecté."""
    result = auditor.audit_table(load_fixture("pl_sum_error.md"), table_id="pl_sum_error")

    assert result.execution_result is not None, "Gemini n'a pas exécuté de code"
    assert len(result.errors_found) >= 1, (
        "L'erreur de somme sur Revenue FY23 n'a pas été détectée.\n"
        f"Execution result:\n{result.execution_result}"
    )


@pytest.mark.integration
def test_percentage_error_is_detected(auditor):
    """pl_percentage_error.md : Variation CA = 60% au lieu de 50% doit être détecté."""
    result = auditor.audit_table(load_fixture("pl_percentage_error.md"), table_id="pl_pct_error")

    assert result.execution_result is not None, "Gemini n'a pas exécuté de code"
    assert len(result.errors_found) >= 1, (
        "L'erreur de pourcentage sur CA Δ n'a pas été détectée.\n"
        f"Execution result:\n{result.execution_result}"
    )


@pytest.mark.integration
def test_multiple_errors_are_detected(auditor):
    """pl_multiple_errors.md : au moins 2 erreurs (somme + pourcentage) doivent être détectées."""
    result = auditor.audit_table(load_fixture("pl_multiple_errors.md"), table_id="pl_multiple")

    assert result.execution_result is not None, "Gemini n'a pas exécuté de code"
    assert len(result.errors_found) >= 2, (
        f"Seulement {len(result.errors_found)} erreur(s) détectée(s), 2 attendues.\n"
        f"Execution result:\n{result.execution_result}"
    )


@pytest.mark.integration
@pytest.mark.parametrize(
    "fixture,expect_errors",
    [
        ("pl_correct.md", False),
        ("pl_sum_error.md", True),
        ("pl_percentage_error.md", True),
        ("pl_multiple_errors.md", True),
    ],
)
def test_parametrized_real_api(auditor, fixture, expect_errors):
    """Test parametrisé couvrant les 4 fixtures avec la vraie API."""
    result = auditor.audit_table(load_fixture(fixture), table_id=fixture)

    has_errors = len(result.errors_found) > 0
    assert has_errors == expect_errors, (
        f"[{fixture}] Attendu has_errors={expect_errors}, obtenu {len(result.errors_found)} erreur(s).\n"
        f"Execution result:\n{result.execution_result}"
    )
