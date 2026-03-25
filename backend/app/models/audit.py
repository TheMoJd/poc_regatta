"""Modèle Audit — un run d'audit sur un document."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Integer, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Audit(Base):
    __tablename__ = "audits"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id"), nullable=False, index=True
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, index=True
    )
    started_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), nullable=False
    )
    celery_task_id: Mapped[str | None] = mapped_column(String(255))

    # Statut et progression
    status: Mapped[str] = mapped_column(
        String(50), default="PENDING", index=True
        # PENDING | PROCESSING | COMPLETED | FAILED
    )
    progress: Mapped[int] = mapped_column(Integer, default=0)
    current_page: Mapped[int] = mapped_column(Integer, default=0)
    total_pages: Mapped[int] = mapped_column(Integer, default=0)

    # Résultats
    report_json: Mapped[dict | None] = mapped_column(JSONB)
    ocr_extraction: Mapped[dict | None] = mapped_column(JSONB)
    annotated_pdf_key: Mapped[str | None] = mapped_column(String(500))
    error_message: Mapped[str | None] = mapped_column(Text)

    # Timestamps
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    # Relations
    document = relationship("Document", back_populates="audits")
    organization = relationship("Organization", back_populates="audits")
    started_by_user = relationship("User", back_populates="audits")
    anomalies = relationship(
        "Anomaly", back_populates="audit", cascade="all, delete-orphan"
    )
