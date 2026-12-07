"""
Router Audits — trigger, progress, report, pdf, list.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_org_id
from app.database import get_db
from app.models.anomaly import Anomaly
from app.models.audit import Audit
from app.schemas.audit import (
    AuditListResponse,
    AuditPdfResponse,
    AuditProgressResponse,
    AuditReportResponse,
    AuditResponse,
)
from app.services.storage_service import StorageService

router = APIRouter(prefix="/api/audits", tags=["audits"])


@router.get("/{audit_id}/progress", response_model=AuditProgressResponse)
def get_audit_progress(
    audit_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: Session = Depends(get_db),
):
    """Polling léger — retourne status + progression."""
    audit = (
        db.query(Audit)
        .filter(
            Audit.id == audit_id,
            Audit.organization_id == org_id,
        )
        .first()
    )
    if not audit:
        raise HTTPException(status_code=404, detail="Audit introuvable")

    return AuditProgressResponse(
        id=audit.id,
        status=audit.status,
        progress=audit.progress,
        current_page=audit.current_page,
        total_pages=audit.total_pages,
    )


@router.get("/{audit_id}/report", response_model=AuditReportResponse)
def get_audit_report(
    audit_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: Session = Depends(get_db),
):
    """Retourne le rapport d'audit complet (JSONB)."""
    audit = (
        db.query(Audit)
        .filter(
            Audit.id == audit_id,
            Audit.organization_id == org_id,
        )
        .first()
    )
    if not audit:
        raise HTTPException(status_code=404, detail="Audit introuvable")
    if audit.status != "COMPLETED":
        raise HTTPException(status_code=409, detail="L'audit n'est pas encore terminé")

    return AuditReportResponse(
        id=audit.id,
        document_id=audit.document_id,
        status=audit.status,
        report=audit.report_json,
        started_at=audit.started_at,
        completed_at=audit.completed_at,
    )


@router.get("/{audit_id}/pdf", response_model=AuditPdfResponse)
def get_audit_pdf(
    audit_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: Session = Depends(get_db),
):
    """Retourne une presigned URL pour télécharger le PDF annoté."""
    audit = (
        db.query(Audit)
        .filter(
            Audit.id == audit_id,
            Audit.organization_id == org_id,
        )
        .first()
    )
    if not audit:
        raise HTTPException(status_code=404, detail="Audit introuvable")
    if not audit.annotated_pdf_key:
        raise HTTPException(status_code=409, detail="PDF annoté non disponible")

    storage = StorageService()
    url = storage.presigned_url(audit.annotated_pdf_key)
    return AuditPdfResponse(url=url)


@router.get("/{audit_id}", response_model=AuditResponse)
def get_audit(
    audit_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: Session = Depends(get_db),
):
    """Récupère le statut et les métadonnées d'un audit."""
    audit = (
        db.query(Audit)
        .filter(
            Audit.id == audit_id,
            Audit.organization_id == org_id,
        )
        .first()
    )
    if not audit:
        raise HTTPException(status_code=404, detail="Audit introuvable")

    anomaly_count = db.query(func.count(Anomaly.id)).filter(Anomaly.audit_id == audit.id).scalar()

    return AuditResponse(
        id=audit.id,
        document_id=audit.document_id,
        status=audit.status,
        progress=audit.progress,
        current_page=audit.current_page,
        total_pages=audit.total_pages,
        error_message=audit.error_message,
        started_at=audit.started_at,
        completed_at=audit.completed_at,
        anomaly_count=anomaly_count,
    )


@router.get("", response_model=AuditListResponse)
def list_audits(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: Session = Depends(get_db),
):
    """Liste les audits de l'organisation (paginé)."""
    query = db.query(Audit).filter(Audit.organization_id == org_id)
    total = query.count()
    audits = (
        query.order_by(Audit.started_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    results = []
    for audit in audits:
        anomaly_count = (
            db.query(func.count(Anomaly.id)).filter(Anomaly.audit_id == audit.id).scalar()
        )
        results.append(
            AuditResponse(
                id=audit.id,
                document_id=audit.document_id,
                status=audit.status,
                progress=audit.progress,
                current_page=audit.current_page,
                total_pages=audit.total_pages,
                error_message=audit.error_message,
                started_at=audit.started_at,
                completed_at=audit.completed_at,
                anomaly_count=anomaly_count,
            )
        )

    return AuditListResponse(audits=results, total=total, page=page, page_size=page_size)
