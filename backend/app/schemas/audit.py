"""Schemas Pydantic pour les audits."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class AuditStartResponse(BaseModel):
    audit_id: uuid.UUID
    status: str


class AuditProgressResponse(BaseModel):
    id: uuid.UUID
    status: str
    progress: int
    current_page: int
    total_pages: int


class AuditResponse(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    status: str
    progress: int
    current_page: int
    total_pages: int
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None
    anomaly_count: int = 0

    model_config = {"from_attributes": True}


class AuditReportResponse(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    status: str
    report: dict[str, Any] | None
    started_at: datetime
    completed_at: datetime | None


class AuditListResponse(BaseModel):
    audits: list[AuditResponse]
    total: int
    page: int
    page_size: int


class AuditPdfResponse(BaseModel):
    url: str
    expires_in: int = 3600
