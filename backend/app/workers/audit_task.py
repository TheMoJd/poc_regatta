"""
Celery task — exécute le pipeline OCR + audit complet en background.
Réutilise le code du POC tel quel (orchestrator, agents, pdf_annotator).
"""

import logging
from datetime import datetime, timezone

from app.celery_app import celery
from app.config import settings
from app.core.extractors.mistral_client import MistralOCRClient
from app.core.orchestrator import AuditOrchestrator
from app.core.pdf_annotator import PDFAnnotator
from app.database import SessionLocal
from app.models.anomaly import Anomaly as AnomalyModel
from app.models.audit import Audit
from app.models.document import Document
from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)


@celery.task(bind=True, max_retries=2, default_retry_delay=30)
def run_audit(self, audit_id: str, document_id: str):
    """
    Pipeline complet : PDF → OCR → 3 agents Gemini → rapport → PDF annoté.

    Appelée via run_audit.delay(audit_id, document_id) depuis l'endpoint API.
    Met à jour la progression en BDD pour le polling côté frontend.
    """
    db = SessionLocal()
    storage = StorageService()

    try:
        audit = db.query(Audit).filter(Audit.id == audit_id).first()
        document = db.query(Document).filter(Document.id == document_id).first()

        if not audit or not document:
            logger.error("Audit %s ou Document %s introuvable", audit_id, document_id)
            return

        audit.status = "PROCESSING"
        db.commit()

        # 1. Télécharger le PDF depuis S3
        pdf_bytes = storage.download(document.storage_key)

        # 2. OCR (Mistral) — code POC identique
        ocr_client = MistralOCRClient(api_key=settings.MISTRAL_API_KEY)
        extraction = ocr_client.extract_from_bytes(pdf_bytes, document.filename)

        if extraction["status"] == "error":
            audit.status = "FAILED"
            audit.error_message = f"Erreur OCR : {extraction.get('error', 'Unknown')}"
            db.commit()
            return

        # Stocker le résultat OCR (pour pouvoir relancer sans refaire l'OCR)
        audit.ocr_extraction = extraction
        audit.total_pages = extraction["metadata"].get("total_pages", 0)
        db.commit()

        # Mettre à jour le page_count du document
        document.page_count = audit.total_pages
        db.commit()

        # 3. Audit (Gemini x3) — code POC identique
        orchestrator = AuditOrchestrator(gemini_api_key=settings.GEMINI_API_KEY)

        def progress_callback(current: int, total: int):
            audit.progress = int(current / total * 100) if total > 0 else 0
            audit.current_page = current
            db.commit()
            # Celery state update (visible dans Flower)
            self.update_state(
                state="PROGRESS",
                meta={"current": current, "total": total},
            )

        report = orchestrator.audit_extraction(
            extraction,
            str(document.id),
            page_callback=progress_callback,
        )

        # 4. PDF annoté — code POC identique
        annotated_pdf = PDFAnnotator().annotate(pdf_bytes, report)
        annotated_key = f"audits/{audit.organization_id}/{audit_id}/annotated.pdf"
        storage.upload(annotated_key, annotated_pdf)

        # 5. Sauvegarder en BDD
        audit.status = "COMPLETED"
        audit.progress = 100
        audit.report_json = report.to_dict()
        audit.annotated_pdf_key = annotated_key
        audit.completed_at = datetime.now(timezone.utc)
        db.commit()

        # 6. Écrire les anomalies dénormalisées (pour filtrage/dashboard)
        _write_anomalies(db, audit, report)

        logger.info("Audit %s terminé avec succès", audit_id)

    except Exception as e:
        logger.error("Erreur audit %s : %s", audit_id, e, exc_info=True)
        try:
            audit.status = "FAILED"
            audit.error_message = str(e)[:1000]
            db.commit()
        except Exception:
            pass
        raise self.retry(exc=e) from e
    finally:
        db.close()


def _write_anomalies(db, audit, report):
    """Écrit les anomalies du rapport dans la table anomalies (dénormalisée)."""
    anomalies = []

    # Anomalies par page
    for page_result in report.pages:
        for a in page_result.anomalies:
            if a.severity == "SYSTEM_ERROR":
                continue
            anomalies.append(
                AnomalyModel(
                    audit_id=audit.id,
                    category=a.category,
                    severity=a.severity,
                    description=a.description,
                    context=a.context,
                    page_number=a.page_number,
                    search_terms=a.search_terms,
                )
            )

    # Anomalies cross-slide
    for a in report.cross_slide_anomalies:
        if a.severity == "SYSTEM_ERROR":
            continue
        anomalies.append(
            AnomalyModel(
                audit_id=audit.id,
                category=a.category,
                severity=a.severity,
                description=a.description,
                context=a.context,
                page_number=a.page_number,
                search_terms=a.search_terms,
            )
        )

    db.add_all(anomalies)
    db.commit()
