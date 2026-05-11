"""
Legislative Service SQLAlchemy models.
"""

from datetime import datetime, date
from decimal import Decimal
from typing import Optional, List
from uuid import uuid4

from sqlalchemy import (
    Column, String, Text, Integer, Date, DateTime,
    Boolean, ForeignKey, UniqueConstraint, Index
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


class MemberOfParliament(Base):
    __tablename__ = "members_of_parliament"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    constituency: Mapped[Optional[str]] = mapped_column(String(255))
    party: Mapped[Optional[str]] = mapped_column(String(100), index=True)
    chamber: Mapped[Optional[str]] = mapped_column(String(50))
    photo_url: Mapped[Optional[str]] = mapped_column(Text)
    contact_email: Mapped[Optional[str]] = mapped_column(String(255))
    attendance_rate: Mapped[Optional[Decimal]] = mapped_column(Decimal(5, 2))
    voting_participation_rate: Mapped[Optional[Decimal]] = mapped_column(Decimal(5, 2))
    term_start: Mapped[Optional[date]] = mapped_column(Date)
    term_end: Mapped[Optional[date]] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    sponsored_bills: Mapped[List["Bill"]] = relationship(
        "Bill", back_populates="sponsor", lazy="dynamic"
    )
    votes: Mapped[List["Vote"]] = relationship(
        "Vote", back_populates="member", lazy="dynamic"
    )

    __table_args__ = (
        Index("idx_mp_chamber", "chamber"),
        Index("idx_mp_active", "is_active"),
    )


class Bill(Base):
    __tablename__ = "bills"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    bill_number: Mapped[str] = mapped_column(String(50), unique=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text)
    full_text: Mapped[Optional[str]] = mapped_column(Text)
    sponsor_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("members_of_parliament.id"))
    status: Mapped[str] = mapped_column(String(50), default="PROPOSED", index=True)
    introduced_date: Mapped[Optional[date]] = mapped_column(Date)
    last_action_date: Mapped[Optional[date]] = mapped_column(Date)
    sector: Mapped[Optional[str]] = mapped_column(String(50))
    tags: Mapped[dict] = mapped_column(JSONB, default=list)
    public_comments_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    sponsor: Mapped[Optional["MemberOfParliament"]] = relationship(
        "MemberOfParliament", back_populates="sponsored_bills"
    )
    votes: Mapped[List["Vote"]] = relationship(
        "Vote", back_populates="bill", lazy="dynamic"
    )
    comments: Mapped[List["BillComment"]] = relationship(
        "BillComment", back_populates="bill", lazy="dynamic"
    )

    __table_args__ = (
        Index("idx_bills_sector", "sector"),
        Index("idx_bills_dates", "introduced_date", "last_action_date"),
    )


class Vote(Base):
    __tablename__ = "votes"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    bill_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("bills.id"))
    member_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("members_of_parliament.id"))
    vote: Mapped[str] = mapped_column(String(20), nullable=False)
    vote_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    session_id: Mapped[Optional[str]] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    bill: Mapped["Bill"] = relationship("Bill", back_populates="votes")
    member: Mapped["MemberOfParliament"] = relationship("MemberOfParliament", back_populates="votes")

    __table_args__ = (
        UniqueConstraint("bill_id", "member_id", name="uq_vote_bill_member"),
        Index("idx_votes_bill", "bill_id"),
        Index("idx_votes_member", "member_id"),
    )


class BillComment(Base):
    __tablename__ = "bill_comments"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    bill_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("bills.id"))
    author_name: Mapped[Optional[str]] = mapped_column(String(255))
    author_email: Mapped[Optional[str]] = mapped_column(String(255))
    comment_text: Mapped[str] = mapped_column(Text, nullable=False)
    sentiment: Mapped[Optional[str]] = mapped_column(String(20))
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    bill: Mapped["Bill"] = relationship("Bill", back_populates="comments")


__all__ = ["Base", "MemberOfParliament", "Bill", "Vote", "BillComment"]
