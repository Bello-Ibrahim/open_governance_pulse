"""
Judicial Service SQLAlchemy models.
"""

from datetime import datetime, date
from decimal import Decimal
from typing import Optional, List
from uuid import uuid4

from sqlalchemy import (
    Column, String, Text, Integer, Date, DateTime,
    Boolean, ForeignKey, Index
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


class Court(Base):
    __tablename__ = "courts"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    court_type: Mapped[Optional[str]] = mapped_column(String(50), index=True)
    jurisdiction: Mapped[Optional[str]] = mapped_column(String(255))
    location: Mapped[Optional[str]] = mapped_column(String(255))
    judges_count: Mapped[Optional[int]] = mapped_column(Integer)
    avg_disposal_days: Mapped[Optional[Decimal]] = mapped_column(Decimal(10, 2))
    pending_cases: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    cases: Mapped[List["Case"]] = relationship(
        "Case", back_populates="court", lazy="dynamic"
    )

    __table_args__ = (
        Index("idx_courts_type", "court_type"),
        Index("idx_courts_location", "location"),
    )


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    case_number: Mapped[str] = mapped_column(String(100), unique=True)
    court_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("courts.id"))
    case_type: Mapped[Optional[str]] = mapped_column(String(100), index=True)
    title: Mapped[Optional[str]] = mapped_column(Text)
    filing_date: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(50), default="PENDING", index=True)
    last_hearing_date: Mapped[Optional[date]] = mapped_column(Date)
    next_hearing_date: Mapped[Optional[date]] = mapped_column(Date)
    decision_date: Mapped[Optional[date]] = mapped_column(Date)
    days_pending: Mapped[Optional[int]] = mapped_column(Integer)
    judge_name: Mapped[Optional[str]] = mapped_column(String(255))
    anonymized_summary: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    court: Mapped["Court"] = relationship("Court", back_populates="cases")
    rulings: Mapped[List["Ruling"]] = relationship(
        "Ruling", back_populates="case", lazy="dynamic"
    )

    __table_args__ = (
        Index("idx_cases_filing", "filing_date"),
        Index("idx_cases_court", "court_id"),
        Index("idx_cases_type_status", "case_type", "status"),
    )


class Ruling(Base):
    __tablename__ = "rulings"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    case_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cases.id"))
    ruling_date: Mapped[date] = mapped_column(Date, nullable=False)
    outcome: Mapped[Optional[str]] = mapped_column(String(100))
    summary: Mapped[Optional[str]] = mapped_column(Text)
    full_text_url: Mapped[Optional[str]] = mapped_column(Text)
    precedent_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    topic_tags: Mapped[dict] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    case: Mapped["Case"] = relationship("Case", back_populates="rulings")

    __table_args__ = (
        Index("idx_rulings_date", "ruling_date"),
        Index("idx_rulings_precedent", "precedent_flag"),
    )


__all__ = ["Base", "Court", "Case", "Ruling"]
