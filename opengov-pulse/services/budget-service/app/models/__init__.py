"""
Budget Service SQLAlchemy models.
"""

from datetime import datetime
from decimal import Decimal
from typing import Optional, List
from uuid import uuid4

from sqlalchemy import (
    Column, String, Text, Integer, Numeric, Date, DateTime,
    Boolean, ForeignKey, Enum as SQLEnum, Index
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


class Budget(Base):
    __tablename__ = "budgets"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    fiscal_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    ministry_code: Mapped[str] = mapped_column(String(20), nullable=False)
    ministry_name: Mapped[str] = mapped_column(String(255), nullable=False)
    allocated_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    spent_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    sector: Mapped[Optional[str]] = mapped_column(String(50), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    spending_records: Mapped[List["SpendingRecord"]] = relationship(
        "SpendingRecord", back_populates="budget", lazy="dynamic"
    )

    __table_args__ = (
        Index("idx_budgets_ministry", "ministry_code"),
        Index("idx_budgets_fiscal_sector", "fiscal_year", "sector"),
    )


class SpendingRecord(Base):
    __tablename__ = "spending_records"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    budget_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("budgets.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    vendor_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("vendors.id"))
    category: Mapped[Optional[str]] = mapped_column(String(100))
    spending_date: Mapped[datetime] = mapped_column(Date, nullable=False, index=True)
    source_document: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    budget: Mapped["Budget"] = relationship("Budget", back_populates="spending_records")
    vendor: Mapped[Optional["Vendor"]] = relationship("Vendor", back_populates="spending_records")


class Vendor(Base):
    __tablename__ = "vendors"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    registration_number: Mapped[Optional[str]] = mapped_column(String(100), unique=True)
    address: Mapped[Optional[str]] = mapped_column(Text)
    total_contracts: Mapped[int] = mapped_column(Integer, default=0)
    total_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    performance_rating: Mapped[Optional[Decimal]] = mapped_column(Numeric(3, 2))
    flags: Mapped[dict] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    spending_records: Mapped[List["SpendingRecord"]] = relationship(
        "SpendingRecord", back_populates="vendor", lazy="dynamic"
    )
    procurements: Mapped[List["Procurement"]] = relationship(
        "Procurement", back_populates="winner_vendor", lazy="dynamic"
    )


class Procurement(Base):
    __tablename__ = "procurements"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    tender_number: Mapped[str] = mapped_column(String(100), unique=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    ministry_code: Mapped[Optional[str]] = mapped_column(String(20))
    estimated_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    contract_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    status: Mapped[str] = mapped_column(String(50), default="OPEN", index=True)
    publication_date: Mapped[Optional[datetime]] = mapped_column(Date)
    closing_date: Mapped[Optional[datetime]] = mapped_column(Date)
    award_date: Mapped[Optional[datetime]] = mapped_column(Date)
    bidders_count: Mapped[Optional[int]] = mapped_column(Integer)
    winner_vendor_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("vendors.id"))
    procurement_method: Mapped[Optional[str]] = mapped_column(String(50))
    anomaly_flags: Mapped[dict] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    winner_vendor: Mapped[Optional["Vendor"]] = relationship("Vendor", back_populates="procurements")

    __table_args__ = (
        Index("idx_procurements_ministry", "ministry_code"),
        Index("idx_procurements_dates", "publication_date", "closing_date"),
    )


__all__ = ["Base", "Budget", "SpendingRecord", "Vendor", "Procurement"]
