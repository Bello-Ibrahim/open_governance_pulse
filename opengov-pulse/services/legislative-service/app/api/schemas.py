"""
Pydantic schemas for Legislative Service API.
"""

from datetime import datetime, date
from decimal import Decimal
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict, EmailStr


class MemberBase(BaseModel):
    name: str = Field(..., max_length=255)
    constituency: Optional[str] = Field(None, max_length=255)
    party: Optional[str] = Field(None, max_length=100)
    chamber: Optional[str] = Field(None, pattern="^(HOUSE|SENATE)$")
    contact_email: Optional[str] = Field(None, max_length=255)


class MemberCreate(MemberBase):
    photo_url: Optional[str] = None
    term_start: Optional[date] = None
    term_end: Optional[date] = None


class MemberUpdate(BaseModel):
    party: Optional[str] = Field(None, max_length=100)
    contact_email: Optional[str] = Field(None, max_length=255)
    photo_url: Optional[str] = None
    is_active: Optional[bool] = None
    attendance_rate: Optional[Decimal] = Field(None, ge=0, le=100)
    voting_participation_rate: Optional[Decimal] = Field(None, ge=0, le=100)


class MemberResponse(MemberBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    photo_url: Optional[str] = None
    attendance_rate: Optional[Decimal] = None
    voting_participation_rate: Optional[Decimal] = None
    term_start: Optional[date] = None
    term_end: Optional[date] = None
    is_active: bool
    created_at: datetime


class MemberDetailResponse(MemberResponse):
    sponsored_bills_count: Optional[int] = None
    votes_cast_count: Optional[int] = None
    voting_record: Optional[dict] = None
    recent_activity: Optional[List[dict]] = None


class BillBase(BaseModel):
    bill_number: str = Field(..., max_length=50)
    title: str
    summary: Optional[str] = None
    sector: Optional[str] = Field(None, max_length=50)


class BillCreate(BillBase):
    full_text: Optional[str] = None
    sponsor_id: Optional[UUID] = None
    introduced_date: Optional[date] = None
    tags: Optional[List[str]] = None


class BillUpdate(BaseModel):
    title: Optional[str] = None
    summary: Optional[str] = None
    full_text: Optional[str] = None
    status: Optional[str] = Field(None, max_length=50)
    last_action_date: Optional[date] = None
    tags: Optional[List[str]] = None


class BillResponse(BillBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sponsor_id: Optional[UUID] = None
    status: str
    introduced_date: Optional[date] = None
    last_action_date: Optional[date] = None
    tags: List[str] = []
    public_comments_count: int
    created_at: datetime


class BillSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    bill_number: str
    title: str
    status: str
    sector: Optional[str] = None


class BillDetailResponse(BillResponse):
    full_text: Optional[str] = None
    sponsor: Optional[MemberResponse] = None
    vote_summary: Optional[dict] = None
    recent_comments: Optional[List["CommentResponse"]] = None


class VoteBase(BaseModel):
    vote: str = Field(..., pattern="^(YES|NO|ABSTAIN|ABSENT)$")


class VoteCreate(VoteBase):
    bill_id: UUID
    member_id: UUID
    vote_date: Optional[datetime] = None
    session_id: Optional[str] = None


class VoteResponse(VoteBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    bill_id: UUID
    member_id: UUID
    vote_date: Optional[datetime] = None
    session_id: Optional[str] = None
    created_at: datetime


class VoteWithMember(VoteResponse):
    member_name: Optional[str] = None
    member_party: Optional[str] = None


class VoteWithBill(VoteResponse):
    bill_number: Optional[str] = None
    bill_title: Optional[str] = None


class CommentBase(BaseModel):
    author_name: Optional[str] = Field(None, max_length=255)
    author_email: Optional[str] = Field(None, max_length=255)
    comment_text: str
    sentiment: Optional[str] = Field(None, pattern="^(SUPPORT|OPPOSE|NEUTRAL)$")


class CommentCreate(CommentBase):
    bill_id: UUID


class CommentResponse(CommentBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    bill_id: UUID
    is_approved: bool
    created_at: datetime


class VoteAnalytics(BaseModel):
    bill_id: UUID
    bill_number: str
    total_votes: int
    yes_votes: int
    no_votes: int
    abstain_votes: int
    absent_members: int
    passed: bool
    by_party: dict


class MemberVotingRecord(BaseModel):
    member_id: UUID
    total_votes: int
    yes_percentage: float
    no_percentage: float
    abstain_percentage: float
    absent_percentage: float
    party_alignment: float


class LegislativeStats(BaseModel):
    total_bills: int
    by_status: dict
    by_sector: dict
    avg_days_to_pass: float
    active_members: int
    avg_attendance: float


BillDetailResponse.model_rebuild()
