"""
Citizen Service SQLAlchemy models.
"""

from datetime import datetime
from typing import Optional, List
from uuid import uuid4

from sqlalchemy import (
    Column, String, Text, Integer, DateTime,
    Boolean, LargeBinary, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


class Grievance(Base):
    __tablename__ = "grievances"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    tracking_number: Mapped[str] = mapped_column(String(50), unique=True)
    agency_code: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    agency_name: Mapped[Optional[str]] = mapped_column(String(255))
    category: Mapped[Optional[str]] = mapped_column(String(100), index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="SUBMITTED", index=True)
    priority: Mapped[Optional[str]] = mapped_column(String(20))
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text)
    satisfaction_rating: Mapped[Optional[int]] = mapped_column(Integer)
    region: Mapped[Optional[str]] = mapped_column(String(100), index=True)
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=False)

    __table_args__ = (
        Index("idx_grievances_agency_status", "agency_code", "status"),
        Index("idx_grievances_submitted", "submitted_at"),
    )


class CitizenFeedback(Base):
    __tablename__ = "citizen_feedback"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    survey_id: Mapped[Optional[str]] = mapped_column(String(50))
    agency_code: Mapped[Optional[str]] = mapped_column(String(20), index=True)
    service_type: Mapped[Optional[str]] = mapped_column(String(100))
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    feedback_text: Mapped[Optional[str]] = mapped_column(Text)
    region: Mapped[Optional[str]] = mapped_column(String(100))
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_feedback_agency", "agency_code"),
        Index("idx_feedback_submitted", "submitted_at"),
    )


class WhistleblowerReport(Base):
    __tablename__ = "whistleblower_reports"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    encrypted_content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    encryption_key_id: Mapped[Optional[str]] = mapped_column(String(100))
    category: Mapped[Optional[str]] = mapped_column(String(100), index=True)
    agency_code: Mapped[Optional[str]] = mapped_column(String(20))
    severity: Mapped[Optional[str]] = mapped_column(String(20), index=True)
    status: Mapped[str] = mapped_column(String(50), default="RECEIVED", index=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    case_officer_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True))
    resolution_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    public_key_fingerprint: Mapped[Optional[str]] = mapped_column(String(64))

    __table_args__ = (
        Index("idx_whistleblower_status", "status"),
        Index("idx_whistleblower_severity", "severity"),
    )


__all__ = ["Base", "Grievance", "CitizenFeedback", "WhistleblowerReport"]
