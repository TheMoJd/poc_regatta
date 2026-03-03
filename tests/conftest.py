"""
Fixtures pytest pour les tests du MathsAuditor.
Fournit le chargement des fixtures Markdown et les mocks de l'API Gemini.
"""

import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Assurer que les imports src.* fonctionnent
sys.path.insert(0, str(Path(__file__).parent.parent))

# ──────────────────────────────────────────────
# Section 1 : Chargement des fichiers fixtures
# ──────────────────────────────────────────────

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _load_fixture(name: str) -> str:
    """Charge un fichier fixture .md par son nom (sans extension)."""
    filepath = FIXTURES_DIR / f"{name}.md"
    return filepath.read_text(encoding="utf-8")


@pytest.fixture
def pl_correct_md():
    return _load_fixture("pl_correct")


@pytest.fixture
def pl_sum_error_md():
    return _load_fixture("pl_sum_error")


@pytest.fixture
def pl_percentage_error_md():
    return _load_fixture("pl_percentage_error")


@pytest.fixture
def pl_multiple_errors_md():
    return _load_fixture("pl_multiple_errors")


# ──────────────────────────────────────────────
# Section 2 : Factory de mock pour les reponses Gemini
# ──────────────────────────────────────────────

def build_gemini_response(
    text_content: str,
    executable_code: str,
    execution_output: str,
) -> MagicMock:
    """
    Construit un MagicMock imitant GenerateContentResponse de Gemini.

    Structure reelle de la reponse Gemini :
      response.candidates[0].content.parts = [
          Part(text="..."),
          Part(executable_code=ExecutableCode(code="...")),
          Part(code_execution_result=CodeExecutionResult(output="...")),
      ]
      response.text -> concatenation des Part.text

    On utilise MagicMock car la vraie GenerateContentResponse.text est un
    @property complexe. Avec MagicMock, on set .text directement.

    IMPORTANT : Les attributs inutilises sont mis a None explicitement.
    Pourquoi ? Parce que hasattr() retourne toujours True sur un MagicMock.
    Le code reel fait :
        if hasattr(part, 'executable_code') and part.executable_code:
    Si on ne met pas None, MagicMock creerait un sous-MagicMock (truthy),
    et le code croirait trouver du code executable sur CHAQUE part.
    """
    # Part avec le texte d'analyse
    text_part = MagicMock()
    text_part.text = text_content
    text_part.executable_code = None
    text_part.code_execution_result = None

    # Part avec le code Python genere
    code_part = MagicMock()
    code_part.text = None
    code_part.executable_code = MagicMock()
    code_part.executable_code.code = executable_code
    code_part.code_execution_result = None

    # Part avec le resultat d'execution
    result_part = MagicMock()
    result_part.text = None
    result_part.executable_code = None
    result_part.code_execution_result = MagicMock()
    result_part.code_execution_result.output = execution_output

    # Assembler la reponse
    mock_response = MagicMock()
    mock_response.candidates = [MagicMock()]
    mock_response.candidates[0].content = MagicMock()
    mock_response.candidates[0].content.parts = [
        text_part, code_part, result_part
    ]
    mock_response.text = text_content

    return mock_response


# ──────────────────────────────────────────────
# Section 3 : Reponses mock pre-construites
# ──────────────────────────────────────────────

MOCK_RESPONSES = {
    "pl_correct": build_gemini_response(
        text_content=(
            "J'ai verifie tous les calculs du tableau Projet Alpha.\n"
            "Toutes les sommes et pourcentages sont corrects."
        ),
        executable_code=(
            "# Verification P&L Projet Alpha\n"
            "ca = [1200, 1800]\n"
            "autres = [300, 200]\n"
            "revenue = [1500, 2000]\n"
            "for i, year in enumerate(['FY22', 'FY23']):\n"
            "    calc = ca[i] + autres[i]\n"
            "    displayed = revenue[i]\n"
            "    status = 'PASS' if calc == displayed else 'FAIL'\n"
            "    print(f'[VERIFICATION] Revenue {year}: {calc} vs {displayed} -> {status}')\n"
        ),
        execution_output=(
            "[VERIFICATION] Revenue FY22: 1500 vs 1500 -> PASS\n"
            "[VERIFICATION] Revenue FY23: 2000 vs 2000 -> PASS\n"
            "[VERIFICATION] COGS FY22: -410 vs -410 -> PASS\n"
            "[VERIFICATION] COGS FY23: -580 vs -580 -> PASS\n"
            "[VERIFICATION] Marge brute FY22: 1090 vs 1090 -> PASS\n"
            "[VERIFICATION] Marge brute FY23: 1420 vs 1420 -> PASS\n"
            "[VERIFICATION] Variation CA: 50.0% vs 50% -> PASS\n"
        ),
    ),
    "pl_sum_error": build_gemini_response(
        text_content=(
            "J'ai verifie tous les calculs du tableau Projet Beta.\n"
            "Une erreur de somme a ete detectee sur le Revenue FY23."
        ),
        executable_code=(
            "# Verification P&L Projet Beta\n"
            "ca_fy23 = 1800\n"
            "autres_fy23 = 200\n"
            "revenue_displayed = 2100\n"
            "revenue_calc = ca_fy23 + autres_fy23\n"
            "print(f'Revenue FY23: {revenue_calc} vs {revenue_displayed}')\n"
        ),
        execution_output=(
            "[VERIFICATION] Revenue FY22: 1500 vs 1500 -> PASS\n"
            "[VERIFICATION] Revenue FY23: 2000 vs 2100 -> FAIL - Ecart de 100\n"
        ),
    ),
    "pl_percentage_error": build_gemini_response(
        text_content=(
            "J'ai verifie tous les calculs du tableau Projet Gamma.\n"
            "Une erreur de pourcentage sur la variation du CA."
        ),
        executable_code=(
            "# Verification P&L Projet Gamma\n"
            "variation_ca = (1800 - 1200) / 1200 * 100\n"
            "print(f'Variation CA: {variation_ca}% vs 60%')\n"
        ),
        execution_output=(
            "[VERIFICATION] Revenue FY22: 1500 vs 1500 -> PASS\n"
            "[VERIFICATION] Revenue FY23: 2000 vs 2000 -> PASS\n"
            "[VERIFICATION] Variation CA: 50.0% vs 60% -> FAIL - Ecart de 10 points\n"
        ),
    ),
    "pl_multiple_errors": build_gemini_response(
        text_content=(
            "J'ai verifie tous les calculs du tableau Projet Delta.\n"
            "Plusieurs erreurs detectees."
        ),
        executable_code=(
            "# Verification P&L Projet Delta\n"
            "# ... code de verification complet\n"
        ),
        execution_output=(
            "[VERIFICATION] Revenue FY22: 1500 vs 1500 -> PASS\n"
            "[VERIFICATION] Revenue FY23: 2000 vs 2100 -> FAIL - Ecart de 100\n"
            "[VERIFICATION] COGS FY22: -410 vs -410 -> PASS\n"
            "[VERIFICATION] Marge brute % FY23: 78.9% vs 85% -> FAIL - Ecart de 6.1 points\n"
        ),
    ),
}


@pytest.fixture
def mock_gemini_response_correct():
    return MOCK_RESPONSES["pl_correct"]


@pytest.fixture
def mock_gemini_response_sum_error():
    return MOCK_RESPONSES["pl_sum_error"]


@pytest.fixture
def mock_gemini_response_pct_error():
    return MOCK_RESPONSES["pl_percentage_error"]


@pytest.fixture
def mock_gemini_response_multiple():
    return MOCK_RESPONSES["pl_multiple_errors"]


# ──────────────────────────────────────────────
# Section 4 : MathsAuditor avec client Gemini mocke
# ──────────────────────────────────────────────

@pytest.fixture
def mock_auditor():
    """
    Cree un MathsAuditor avec un client Gemini mocke.

    Retourne (auditor, mock_client) pour que le test puisse configurer :
        mock_client.models.generate_content.return_value = <mock_response>
    avant d'appeler auditor.audit_table().
    """
    with patch.dict(os.environ, {"GEMINI_API_KEY": "test-fake-key"}):
        with patch("src.agents.maths_auditor.genai.Client") as MockClientClass:
            mock_client_instance = MagicMock()
            MockClientClass.return_value = mock_client_instance

            from src.agents.maths_auditor import MathsAuditor
            auditor = MathsAuditor(api_key="test-fake-key")

            yield auditor, mock_client_instance
