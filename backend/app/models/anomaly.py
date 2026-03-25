"""Modèle Anomaly — anomalie dénormalisée pour filtrage/dashboard."""

import uuid

from sqlalchemy import String, Integer, Text, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Anomaly(Base):
    __tablename__ = "anomalies"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    audit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("audits.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str | None] = mapped_column(
        String(50)  # MATH | SEMANTIC | CROSS_REF
    )
    severity: Mapped[str | None] = mapped_column(
        String(50), index=True  # CRITICAL | LOW_CONFIDENCE
    )
    description: Mapped[str | None] = mapped_column(Text)
    context: Mapped[str | None] = mapped_column(String(255))
    page_number: Mapped[int | None] = mapped_column(Integer)
    search_terms: Mapped[list | None] = mapped_column(JSONB)

    # Relations
    audit = relationship("Audit", back_populates="anomalies")
