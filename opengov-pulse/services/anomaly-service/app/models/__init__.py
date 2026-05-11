"""
Anomaly Service SQLAlchemy models.
"""

from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import uuid4

from sqlalchemy import (
    Column, String, Text, DateTime, Boolean, Numeric, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


class AnomalyAlert(Base):
    __tablename__ = "anomaly_alerts"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    entity_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    anomaly_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(5, 4))
    description: Mapped[Optional[str]] = mapped_column(Text)
    ai_explanation: Mapped[Optional[str]] = mapped_column(Text)
    detection_method: Mapped[Optional[str]] = mapped_column(String(50))
    is_reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    is_false_positive: Mapped[Optional[bool]] = mapped_column(Boolean)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(255))
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_alerts_entity", "entity_type", "entity_id"),
        Index("idx_alerts_severity_reviewed", "severity", "is_reviewed"),
        Index("idx_alerts_created", "created_at"),
    )


__all__ = ["Base", "AnomalyAlert"]
