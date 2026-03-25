"""
Tests pour la Celery task run_audit et la fonction _write_anomalies.

Tous les services externes (S3, Mistral, Gemini) sont mockés.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock, PropertyMock

import pytest

from app.models.audit import Audit
from app.models.anomaly import Anomaly as AnomalyModel
from app.models.document import Document


# ---------------------------------------------------------------------------
# Helpers — simuler les dataclasses du orchestrator
# ---------------------------------------------------------------------------


@dataclass
class FakeAnomaly:
    category: str = "MATH"
    severity: str = "CRITICAL"
    description: str = "Erreur de somme"
    context: str = "page1_table1"
    page_number: int = 1
    search_terms: list = field(default_factory=lambda: ["100", "200"])


@dataclass
class FakePageResult:
    page_number: int = 1
    anomalies: list = field(default_factory=list)


@dataclass
class FakeReport:
    document_id: str = "doc-123"
    total_pages: int = 2
    pages: list = field(default_factory=list)
    cross_slide_anomalies: list = field(default_factory=list)
    summary: dict = field(default_factory=dict)

    def to_dict(self):
        return {
            "document_id": self.document_id,
            "total_pages": self.total_pages,
            "pages": [],
            "summary": self.summary,
        }


# ---------------------------------------------------------------------------
# Tests _write_anomalies
# ---------------------------------------------------------------------------


class TestWriteAnomalies:
    def test_write_page_anomalies(self, db, audit):
        from app.workers.audit_task import _write_anomalies

        report = FakeReport(
            pages=[
                FakePageResult(
                    page_number=1,
                    anomalies=[
                        FakeAnomaly(severity="CRITICAL", description="Somme fausse"),
                        FakeAnomaly(severity="LOW_CONFIDENCE", description="Arrondi douteux"),
                    ],
                ),
            ],
            cross_slide_anomalies=[],
        )
        _write_anomalies(db, audit, report)

        anomalies = db.query(AnomalyModel).filter(AnomalyModel.audit_id == audit.id).all()
        assert len(anomalies) == 2
        assert anomalies[0].category == "MATH"

    def test_write_cross_slide_anomalies(self, db, audit):
        from app.workers.audit_task import _write_anomalies

        report = FakeReport(
            pages=[],
            cross_slide_anomalies=[
                FakeAnomaly(
                    category="CROSS_REF",
                    severity="CRITICAL",
                    description="KPI incohérent entre pages",
                    context="cross_slide",
                    page_number=0,
                ),
            ],
        )
        _write_anomalies(db, audit, report)

        anomalies = db.query(AnomalyModel).filter(AnomalyModel.audit_id == audit.id).all()
        assert len(anomalies) == 1
        assert anomalies[0].category == "CROSS_REF"

    def test_system_error_anomalies_skipped(self, db, audit):
        from app.workers.audit_task import _write_anomalies

        report = FakeReport(
            pages=[
                FakePageResult(
                    page_number=1,
                    anomalies=[
                        FakeAnomaly(severity="SYSTEM_ERROR", description="API timeout"),
                        FakeAnomaly(severity="CRITICAL", description="Vraie erreur"),
                    ],
                ),
            ],
            cross_slide_anomalies=[
                FakeAnomaly(severity="SYSTEM_ERROR", description="Timeout cross"),
            ],
        )
        _write_anomalies(db, audit, report)

        anomalies = db.query(AnomalyModel).filter(AnomalyModel.audit_id == audit.id).all()
        # Seule l'anomalie CRITICAL doit être sauvegardée
        assert len(anomalies) == 1
        assert anomalies[0].severity == "CRITICAL"

    def test_write_empty_report(self, db, audit):
        from app.workers.audit_task import _write_anomalies

        report = FakeReport(pages=[], cross_slide_anomalies=[])
        _write_anomalies(db, audit, report)

        anomalies = db.query(AnomalyModel).filter(AnomalyModel.audit_id == audit.id).all()
        assert len(anomalies) == 0


# ---------------------------------------------------------------------------
# Tests run_audit (pipeline complète mockée)
# ---------------------------------------------------------------------------


class TestRunAuditTask:
    """
    Tests de la pipeline run_audit.

    run_audit est un Celery task avec bind=True.
    On mock la session BDD complètement car SQLite ne gère pas
    les comparaisons UUID/string comme PostgreSQL.
    """

    @patch("app.workers.audit_task.PDFAnnotator")
    @patch("app.workers.audit_task.AuditOrchestrator")
    @patch("app.workers.audit_task.MistralOCRClient")
    @patch("app.workers.audit_task.StorageService")
    @patch("app.workers.audit_task.SessionLocal")
    def test_successful_audit_pipeline(
        self,
        mock_session_cls,
        mock_storage_cls,
        mock_ocr_cls,
        mock_orchestrator_cls,
        mock_annotator_cls,
    ):
        from app.workers.audit_task import run_audit

        # Créer des objets mock pour audit et document
        mock_audit = MagicMock()
        mock_audit.id = uuid.uuid4()
        mock_audit.organization_id = uuid.uuid4()

        mock_document = MagicMock()
        mock_document.id = uuid.uuid4()
        mock_document.filename = "test.pdf"
        mock_document.storage_key = "documents/test/original.pdf"

        # Mock session — retourne audit ou document selon le filtre
        mock_db = MagicMock()
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.side_effect = [mock_audit, mock_document]
        mock_session_cls.return_value = mock_db

        # Mock S3
        mock_storage = MagicMock()
        mock_storage.download.return_value = b"%PDF-fake"
        mock_storage_cls.return_value = mock_storage

        # Mock OCR
        mock_ocr = MagicMock()
        mock_ocr.extract_from_bytes.return_value = {
            "status": "success",
            "pages": [{"markdown": "# Page 1", "tables": []}],
            "metadata": {"total_pages": 1},
        }
        mock_ocr_cls.return_value = mock_ocr

        # Mock orchestrator
        mock_orchestrator = MagicMock()
        fake_report = FakeReport(
            pages=[FakePageResult(page_number=1, anomalies=[])],
            cross_slide_anomalies=[],
            summary={"total_anomalies": 0},
        )
        mock_orchestrator.audit_extraction.return_value = fake_report
        mock_orchestrator_cls.return_value = mock_orchestrator

        # Mock PDF annotator
        mock_annotator = MagicMock()
        mock_annotator.annotate.return_value = b"%PDF-annotated"
        mock_annotator_cls.return_value = mock_annotator

        # Exécuter
        result = run_audit.apply(args=[str(mock_audit.id), str(mock_document.id)])

        # Vérifications
        assert mock_audit.status == "COMPLETED"
        assert mock_audit.progress == 100
        mock_storage.download.assert_called_once()
        mock_storage.upload.assert_called_once()
        mock_db.commit.assert_called()

    @patch("app.workers.audit_task.MistralOCRClient")
    @patch("app.workers.audit_task.StorageService")
    @patch("app.workers.audit_task.SessionLocal")
    def test_ocr_failure_sets_status_failed(
        self,
        mock_session_cls,
        mock_storage_cls,
        mock_ocr_cls,
    ):
        from app.workers.audit_task import run_audit

        mock_audit = MagicMock()
        mock_audit.id = uuid.uuid4()

        mock_document = MagicMock()
        mock_document.id = uuid.uuid4()
        mock_document.filename = "test.pdf"
        mock_document.storage_key = "documents/test/original.pdf"

        mock_db = MagicMock()
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.side_effect = [mock_audit, mock_document]
        mock_session_cls.return_value = mock_db

        mock_storage = MagicMock()
        mock_storage.download.return_value = b"%PDF-fake"
        mock_storage_cls.return_value = mock_storage

        mock_ocr = MagicMock()
        mock_ocr.extract_from_bytes.return_value = {
            "status": "error",
            "error": "OCR API timeout",
        }
        mock_ocr_cls.return_value = mock_ocr

        result = run_audit.apply(args=[str(mock_audit.id), str(mock_document.id)])

        assert mock_audit.status == "FAILED"
        assert "OCR" in mock_audit.error_message

    @patch("app.workers.audit_task.SessionLocal")
    def test_missing_audit_returns_early(self, mock_session_cls):
        from app.workers.audit_task import run_audit

        mock_db = MagicMock()
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = None  # Ni audit ni document trouvé
        mock_session_cls.return_value = mock_db

        result = run_audit.apply(args=[str(uuid.uuid4()), str(uuid.uuid4())])

        # Pas de crash, retour silencieux
        mock_db.close.assert_called_once()
