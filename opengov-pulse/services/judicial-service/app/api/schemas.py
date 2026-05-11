"""
Pydantic schemas for Judicial Service API.
"""

from datetime import datetime, date
from decimal import Decimal
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


class CourtBase(BaseModel):
    name: str = Field(..., max_length=255)
    court_type: Optional[str] = Field(None, max_length=50)
    jurisdiction: Optional[str] = Field(None, max_length=255)
    location: Optional[str] = Field(None, max_length=255)


class CourtCreate(CourtBase):
    judges_count: Optional[int] = Field(None, ge=0)


class CourtUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=255)
    judges_count: Optional[int] = Field(None, ge=0)
    avg_disposal_days: Optional[Decimal] = Field(None, ge=0)
    pending_cases: Optional[int] = Field(None, ge=0)


class CourtResponse(CourtBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    judges_count: Optional[int] = None
    avg_disposal_days: Optional[Decimal] = None
    pending_cases: int
    created_at: datetime


class CourtDetailResponse(CourtResponse):
    recent_cases: Optional[List["CaseSummaryResponse"]] = None
    performance_metrics: Optional[dict] = None


class CaseBase(BaseModel):
    case_number: str = Field(..., max_length=100)
    case_type: Optional[str] = Field(None, max_length=100)
    title: Optional[str] = None


class CaseCreate(CaseBase):
    court_id: UUID
    filing_date: Optional[date] = None
    judge_name: Optional[str] = Field(None, max_length=255)
    anonymized_summary: Optional[str] = None


class CaseUpdate(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = Field(None, max_length=50)
    last_hearing_date: Optional[date] = None
    next_hearing_date: Optional[date] = None
    decision_date: Optional[date] = None
    judge_name: Optional[str] = Field(None, max_length=255)
    anonymized_summary: Optional[str] = None


class CaseResponse(CaseBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    court_id: UUID
    status: str
    filing_date: Optional[date] = None
    last_hearing_date: Optional[date] = None
    next_hearing_date: Optional[date] = None
    decision_date: Optional[date] = None
    days_pending: Optional[int] = None
    judge_name: Optional[str] = None
    created_at: datetime


class CaseSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_number: str
    title: Optional[str] = None
    status: str
    case_type: Optional[str] = None


class CaseDetailResponse(CaseResponse):
    anonymized_summary: Optional[str] = None
    court: Optional[CourtResponse] = None
    rulings: Optional[List["RulingResponse"]] = None


class RulingBase(BaseModel):
    ruling_date: date
    outcome: Optional[str] = Field(None, max_length=100)
    summary: Optional[str] = None


class RulingCreate(RulingBase):
    case_id: UUID
    full_text_url: Optional[str] = None
    precedent_flag: bool = False
    topic_tags: Optional[List[str]] = None


class RulingUpdate(BaseModel):
    summary: Optional[str] = None
    full_text_url: Optional[str] = None
    precedent_flag: Optional[bool] = None
    topic_tags: Optional[List[str]] = None


class RulingResponse(RulingBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    full_text_url: Optional[str] = None
    precedent_flag: bool
    topic_tags: List[str] = []
    created_at: datetime


class RulingDetailResponse(RulingResponse):
    case: Optional[CaseSummaryResponse] = None


class CourtMetrics(BaseModel):
    court_id: UUID
    court_name: str
    total_cases: int
    pending_cases: int
    decided_cases: int
    avg_disposal_days: float
    clearance_rate: float
    by_case_type: dict


class JudicialStats(BaseModel):
    total_courts: int
    total_cases: int
    pending_cases: int
    decided_cases: int
    avg_disposal_days: float
    by_court_type: dict
    by_case_type: dict
    by_status: dict


class CaseAgeDistribution(BaseModel):
    range_0_30: int
    range_31_90: int
    range_91_180: int
    range_181_365: int
    range_over_365: int


CaseDetailResponse.model_rebuild()
CourtDetailResponse.model_rebuild()
