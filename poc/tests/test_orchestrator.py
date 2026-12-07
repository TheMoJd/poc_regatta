"""
Tests pour l'orchestrateur et les utilitaires du pipeline d'audit.

2 classes de tests :
1. TestExtractTableMarkdown - teste l'utilitaire d'extraction de tables
2. TestAuditOrchestrator   - teste le pipeline complet avec mocks
"""

import os
from unittest.mock import MagicMock, patch

import pytest
from src.agents.cross_checker import CrossSlideAuditResult
from src.agents.maths_auditor import MathsAuditResult
from src.agents.semantic_auditor import SemanticAuditResult
from src.core.utils import extract_table_markdown

# ══════════════════════════════════════════════
# CLASSE 1 : Test extract_table_markdown()
# ══════════════════════════════════════════════


class TestExtractTableMarkdown:
    """Teste la fonction utilitaire qui extrait le markdown brut des tables OCR."""

    def test_raw_markdown_returned_as_is(self):
        """Un tableau markdown brut (commence par |) est retourné tel quel."""
        raw = "| Col1 | Col2 |\n| --- | --- |\n| A | B |"
        assert extract_table_markdown(raw) == raw

    def test_ocr_object_format_double_quotes(self):
        """Le format id='...' content=\"...\" format_='markdown' est parsé correctement."""
        raw = (
            "id='tbl-0.md' content=\""
            "| Col1 | Col2 |\\n| --- | --- |\\n| A | B |"
            "\" format_='markdown'"
        )
        result = extract_table_markdown(raw)
        assert result.startswith("| Col1 |")
        assert "\n" in result  # \\n remplacé par \n

    def test_ocr_object_format_single_quotes(self):
        """Le format avec apostrophes simples fonctionne aussi."""
        raw = "id='tbl-0.md' content='| Col1 | Col2 |\\n| --- | --- |' format_='markdown'"
        result = extract_table_markdown(raw)
        assert result.startswith("| Col1 |")

    def test_empty_string_returns_empty(self):
        """Une chaîne vide retourne une chaîne vide."""
        assert extract_table_markdown("") == ""

    def test_none_returns_empty(self):
        """None retourne une chaîne vide."""
        assert extract_table_markdown(None) == ""

    def test_whitespace_only_returns_empty(self):
        """Des espaces uniquement retourne une chaîne vide."""
        assert extract_table_markdown("   \n  ") == ""

    def test_unrecognized_format_returned_as_is(self):
        """Un format non reconnu est retourné tel quel (fallback)."""
        raw = "Some random text without pipe"
        assert extract_table_markdown(raw) == raw


# ══════════════════════════════════════════════
# CLASSE 2 : Test AuditOrchestrator
# ══════════════════════════════════════════════

# -- Helpers pour construire les mocks --


def _make_extraction_result(pages_data: list) -> dict:
    """Construit un dict extraction_result simulé."""
    tables_all = []
    pages = []
    for page_num, tables in pages_data:
        page_tables = []
        for t_idx, t_content in enumerate(tables, start=1):
            table = {
                "table_id": f"page{page_num}_table{t_idx}",
                "content": t_content,
            }
            page_tables.append(table)
            tables_all.append(table)
        pages.append(
            {
                "page_number": page_num,
                "content": f"Page {page_num} content",
                "header": None,
                "footer": None,
                "tables": page_tables,
            }
        )
    return {
        "status": "success",
        "pages": pages,
        "tables": tables_all,
        "images": [],
        "metadata": {"total_pages": len(pages), "model": "mistral-ocr-latest"},
    }


def _make_error_extraction() -> dict:
    """Construit un dict extraction_result en erreur."""
    return {
        "status": "error",
        "error": "API timeout",
        "pages": [],
        "tables": [],
        "metadata": {},
    }


SAMPLE_TABLE_MD = "| Projet | FY22 | FY23 |\n| --- | --- | --- |\n| CA | 100 | 200 |"


def _make_clean_semantic_result(page_id: str = "page1") -> SemanticAuditResult:
    """Crée un résultat SemanticAuditor sans anomalies."""
    return SemanticAuditResult(
        page_id=page_id,
        summary="Aucune anomalie",
        findings=[],
        raw_response="{}",
    )


@pytest.fixture
def mock_orchestrator():
    """
    Crée un AuditOrchestrator avec MistralOCRClient, MathsAuditor
    et SemanticAuditor mockés.

    Retourne (orchestrator, mock_ocr_client, mock_maths_auditor).
    """
    with patch.dict(
        os.environ,
        {
            "MISTRAL_API_KEY": "test-mistral-key",
            "GEMINI_API_KEY": "test-gemini-key",
        },
    ):
        with (
            patch("src.core.orchestrator.MistralOCRClient") as MockOCR,
            patch("src.core.orchestrator.MathsAuditor") as MockMaths,
            patch("src.core.orchestrator.SemanticAuditor") as MockSemantic,
            patch("src.core.orchestrator.CrossSlideAuditor") as MockCrossSlide,
        ):
            mock_ocr = MagicMock()
            mock_maths = MagicMock()
            mock_semantic = MagicMock()
            mock_cross_slide = MagicMock()
            MockOCR.return_value = mock_ocr
            MockMaths.return_value = mock_maths
            MockSemantic.return_value = mock_semantic
            MockCrossSlide.return_value = mock_cross_slide

            # Par défaut, le SemanticAuditor ne trouve rien
            mock_semantic.audit_page.return_value = _make_clean_semantic_result()

            # Par défaut, le CrossSlideAuditor ne trouve rien
            mock_cross_slide.audit_document.return_value = CrossSlideAuditResult(
                document_id="test",
                findings=[],
                summary="Aucune incoherence",
                raw_response="{}",
            )

            from src.core.orchestrator import AuditOrchestrator

            orchestrator = AuditOrchestrator(
                mistral_api_key="test-mistral-key",
                gemini_api_key="test-gemini-key",
            )

            yield orchestrator, mock_ocr, mock_maths


class TestAuditOrchestrator:
    """Tests d'intégration du pipeline complet avec APIs mockées."""

    def test_clean_document_no_errors(self, mock_orchestrator):
        """Un document avec tables correctes produit un rapport CLEAN."""
        orch, mock_ocr, mock_maths = mock_orchestrator

        # OCR retourne 1 page avec 1 table
        mock_ocr.extract_from_file.return_value = _make_extraction_result(
            [
                (1, [SAMPLE_TABLE_MD]),
            ]
        )

        # MathsAuditor ne trouve aucune erreur
        mock_maths.audit_table.return_value = MathsAuditResult(
            table_id="page1_table1",
            executable_code="print('PASS')",
            execution_result="[VERIFICATION] CA -> PASS",
            summary="Aucune erreur",
            errors_found=[],
            raw_response="Tout est correct",
        )

        report = orch.audit_pdf("input/test.pdf")

        assert report.document_id == "test"
        assert len(report.pages) == 1
        assert report.pages[0].status == "CLEAN"
        assert report.pages[0].anomalies == []
        assert report.summary["total_anomalies"] == 0
        assert report.summary["pages_clean"] == 1

    def test_flagged_document_with_errors(self, mock_orchestrator):
        """Un document avec erreurs produit un rapport FLAGGED + anomalies."""
        orch, mock_ocr, mock_maths = mock_orchestrator

        mock_ocr.extract_from_file.return_value = _make_extraction_result(
            [
                (1, [SAMPLE_TABLE_MD]),
            ]
        )

        mock_maths.audit_table.return_value = MathsAuditResult(
            table_id="page1_table1",
            executable_code="assert False",
            execution_result="FAIL - Ecart de 100",
            summary="1 erreur(s)",
            errors_found=[
                {
                    "type": "calculation_error",
                    "description": "Revenue FY23: FAIL - Ecart de 100",
                    "severity": "high",
                }
            ],
            raw_response="Erreur détectée",
        )

        report = orch.audit_pdf("input/test.pdf")

        assert report.pages[0].status == "FLAGGED"
        assert len(report.pages[0].anomalies) == 1
        anomaly = report.pages[0].anomalies[0]
        assert anomaly.category == "MATH"
        assert anomaly.severity == "CRITICAL"
        assert "FAIL" in anomaly.description
        assert report.summary["total_anomalies"] == 1
        assert report.summary["pages_flagged"] == 1

    def test_extraction_error_produces_unreadable(self, mock_orchestrator):
        """Si l'extraction OCR échoue, le rapport contient UNREADABLE."""
        orch, mock_ocr, mock_maths = mock_orchestrator

        mock_ocr.extract_from_file.return_value = _make_error_extraction()

        report = orch.audit_pdf("input/test.pdf")

        assert report.pages[0].status == "UNREADABLE"
        assert report.summary["pages_unreadable"] == 1
        assert "Extraction OCR" in report.pages[0].anomalies[0].description
        # MathsAuditor ne doit pas être appelé
        mock_maths.audit_table.assert_not_called()

    def test_audit_error_does_not_crash_pipeline(self, mock_orchestrator):
        """Si MathsAuditor lève une exception, le pipeline continue."""
        orch, mock_ocr, mock_maths = mock_orchestrator

        mock_ocr.extract_from_file.return_value = _make_extraction_result(
            [
                (1, [SAMPLE_TABLE_MD]),
                (2, [SAMPLE_TABLE_MD]),
            ]
        )

        # Page 1 : l'audit crash
        # Page 2 : l'audit retourne un résultat propre
        mock_maths.audit_table.side_effect = [
            RuntimeError("Gemini API timeout"),
            MathsAuditResult(
                table_id="page2_table1",
                executable_code="ok",
                execution_result="PASS",
                summary="OK",
                errors_found=[],
                raw_response="OK",
            ),
        ]

        report = orch.audit_pdf("input/test.pdf")

        assert len(report.pages) == 2
        # Page 1 flagged à cause de l'erreur système
        assert report.pages[0].status == "FLAGGED"
        assert report.pages[0].anomalies[0].category == "SYSTEM"
        # Page 2 clean
        assert report.pages[1].status == "CLEAN"

    def test_page_without_tables_is_clean(self, mock_orchestrator):
        """Une page sans tableaux est automatiquement CLEAN."""
        orch, mock_ocr, mock_maths = mock_orchestrator

        mock_ocr.extract_from_file.return_value = _make_extraction_result(
            [
                (1, []),  # pas de tables
            ]
        )

        report = orch.audit_pdf("input/test.pdf")

        assert report.pages[0].status == "CLEAN"
        mock_maths.audit_table.assert_not_called()

    def test_multiple_tables_per_page(self, mock_orchestrator):
        """Plusieurs tables sur une page sont toutes auditées."""
        orch, mock_ocr, mock_maths = mock_orchestrator

        mock_ocr.extract_from_file.return_value = _make_extraction_result(
            [
                (1, [SAMPLE_TABLE_MD, SAMPLE_TABLE_MD]),
            ]
        )

        mock_maths.audit_table.return_value = MathsAuditResult(
            table_id="t",
            executable_code="ok",
            execution_result="PASS",
            summary="OK",
            errors_found=[],
            raw_response="OK",
        )

        report = orch.audit_pdf("input/test.pdf")

        assert mock_maths.audit_table.call_count == 2
        assert report.pages[0].status == "CLEAN"

    def test_audit_pdf_bytes_entry_point(self, mock_orchestrator):
        """Le point d'entrée bytes (Streamlit) fonctionne."""
        orch, mock_ocr, mock_maths = mock_orchestrator

        mock_ocr.extract_from_bytes.return_value = _make_extraction_result(
            [
                (1, [SAMPLE_TABLE_MD]),
            ]
        )
        mock_maths.audit_table.return_value = MathsAuditResult(
            table_id="t",
            executable_code="ok",
            execution_result="PASS",
            summary="OK",
            errors_found=[],
            raw_response="OK",
        )

        report = orch.audit_pdf_bytes(b"fake-pdf", "test.pdf")

        mock_ocr.extract_from_bytes.assert_called_once_with(
            b"fake-pdf", "test.pdf", preprocess=False
        )
        assert report.document_id == "test"

    def test_to_dict_format_matches_specs(self, mock_orchestrator):
        """to_dict() produit le format JSON conforme aux spécifications."""
        orch, mock_ocr, mock_maths = mock_orchestrator

        mock_ocr.extract_from_file.return_value = _make_extraction_result(
            [
                (1, [SAMPLE_TABLE_MD]),
            ]
        )
        mock_maths.audit_table.return_value = MathsAuditResult(
            table_id="page1_table1",
            executable_code="ok",
            execution_result="FAIL",
            summary="1 erreur",
            errors_found=[
                {
                    "type": "calculation_error",
                    "description": "FAIL",
                    "severity": "high",
                }
            ],
            raw_response="err",
        )

        report = orch.audit_pdf("input/test.pdf")
        d = report.to_dict()

        # Structure de premier niveau
        assert "document_id" in d
        assert "audit_date" in d
        assert "pages" in d
        assert "summary" in d

        # Structure d'une page
        page = d["pages"][0]
        assert "page_number" in page
        assert "status" in page
        assert "anomalies" in page

        # Structure d'une anomalie
        anomaly = page["anomalies"][0]
        assert set(anomaly.keys()) == {
            "id",
            "category",
            "severity",
            "description",
            "context",
            "page_number",
        }

    def test_error_ids_are_unique(self, mock_orchestrator):
        """Chaque anomalie a un id unique dans le rapport."""
        orch, mock_ocr, mock_maths = mock_orchestrator

        mock_ocr.extract_from_file.return_value = _make_extraction_result(
            [
                (1, [SAMPLE_TABLE_MD]),
                (2, [SAMPLE_TABLE_MD]),
            ]
        )
        mock_maths.audit_table.return_value = MathsAuditResult(
            table_id="t",
            executable_code="ok",
            execution_result="FAIL line1\nFAIL line2",
            summary="2 erreurs",
            errors_found=[
                {"type": "e", "description": "FAIL 1", "severity": "high"},
                {"type": "e", "description": "FAIL 2", "severity": "high"},
            ],
            raw_response="err",
        )

        report = orch.audit_pdf("input/test.pdf")

        all_ids = [a.id for p in report.pages for a in p.anomalies]
        assert len(all_ids) == len(set(all_ids))  # tous uniques
