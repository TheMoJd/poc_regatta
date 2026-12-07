"""
Router Documents — upload, list, get, delete, download.
"""

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_org_id, get_current_user
from app.config import settings
from app.database import get_db
from app.models.audit import Audit
from app.models.document import Document
from app.models.user import User
from app.schemas.audit import AuditStartResponse
from app.schemas.document import (
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
)
from app.services.storage_service import StorageService
from app.workers.audit_task import run_audit

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentUploadResponse, status_code=201)
def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload un PDF et le stocke dans S3."""
    # Validation
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Seuls les fichiers PDF sont acceptés")

    content = file.file.read()
    file_size = len(content)

    if file_size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"Fichier trop volumineux (max {settings.MAX_UPLOAD_SIZE_MB} MB)",
        )

    # Stocker dans S3
    doc_id = uuid.uuid4()
    storage_key = f"documents/{current_user.organization_id}/{doc_id}/original.pdf"
    storage = StorageService()
    storage.upload(storage_key, content)

    # Enregistrer en BDD
    document = Document(
        id=doc_id,
        filename=file.filename,
        file_size=file_size,
        storage_key=storage_key,
        organization_id=current_user.organization_id,
        uploaded_by=current_user.id,
    )
    db.add(document)
    db.commit()

    return DocumentUploadResponse(
        id=document.id,
        filename=document.filename,
        file_size=file_size,
    )


@router.get("", response_model=DocumentListResponse)
def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: Session = Depends(get_db),
):
    """Liste les documents de l'organisation (paginé)."""
    query = db.query(Document).filter(
        Document.organization_id == org_id,
        Document.is_deleted == False,
    )
    total = query.count()
    docs = (
        query.order_by(Document.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    documents = []
    for doc in docs:
        audit_count = db.query(func.count(Audit.id)).filter(Audit.document_id == doc.id).scalar()
        documents.append(
            DocumentResponse(
                id=doc.id,
                filename=doc.filename,
                file_size=doc.file_size,
                page_count=doc.page_count,
                created_at=doc.created_at,
                audit_count=audit_count,
            )
        )

    return DocumentListResponse(documents=documents, total=total, page=page, page_size=page_size)


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: Session = Depends(get_db),
):
    """Récupère les métadonnées d'un document."""
    doc = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.organization_id == org_id,
            Document.is_deleted == False,
        )
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document introuvable")

    audit_count = db.query(func.count(Audit.id)).filter(Audit.document_id == doc.id).scalar()

    return DocumentResponse(
        id=doc.id,
        filename=doc.filename,
        file_size=doc.file_size,
        page_count=doc.page_count,
        created_at=doc.created_at,
        audit_count=audit_count,
    )


@router.delete("/{document_id}", status_code=204)
def delete_document(
    document_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: Session = Depends(get_db),
):
    """Soft-delete un document."""
    doc = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.organization_id == org_id,
            Document.is_deleted == False,
        )
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document introuvable")

    doc.is_deleted = True
    db.commit()


@router.get("/{document_id}/download")
def download_document(
    document_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: Session = Depends(get_db),
):
    """Retourne une presigned URL pour télécharger le PDF original."""
    doc = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.organization_id == org_id,
            Document.is_deleted == False,
        )
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document introuvable")

    storage = StorageService()
    url = storage.presigned_url(doc.storage_key)
    return {"url": url, "filename": doc.filename}


@router.post(
    "/{document_id}/audit",
    response_model=AuditStartResponse,
    status_code=202,
    tags=["audits"],
)
def start_audit(
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lance un audit en background via Celery. Retourne immédiatement."""
    doc = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.organization_id == current_user.organization_id,
            Document.is_deleted == False,
        )
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document introuvable")

    audit = Audit(
        document_id=doc.id,
        organization_id=current_user.organization_id,
        started_by=current_user.id,
    )
    db.add(audit)
    db.commit()
    db.refresh(audit)

    task = run_audit.delay(str(audit.id), str(doc.id))

    audit.celery_task_id = task.id
    db.commit()

    return AuditStartResponse(audit_id=audit.id, status="PENDING")
