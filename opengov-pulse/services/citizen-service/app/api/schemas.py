"""
Pydantic schemas for Citizen Service API.
"""

from datetime import datetime
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


class GrievanceBase(BaseModel):
    agency_code: str = Field(..., max_length=20)
    agency_name: Optional[str] = Field(None, max_length=255)
    category: Optional[str] = Field(None, max_length=100)
    description: str
    region: Optional[str] = Field(None, max_length=100)


class GrievanceCreate(GrievanceBase):
    priority: Optional[str] = Field(None, pattern="^(LOW|MEDIUM|HIGH|URGENT)$")
    is_anonymous: bool = False


class GrievanceUpdate(BaseModel):
    status: Optional[str] = Field(None, max_length=50)
    priority: Optional[str] = Field(None, pattern="^(LOW|MEDIUM|HIGH|URGENT)$")
    resolution_notes: Optional[str] = None


class GrievanceRating(BaseModel):
    satisfaction_rating: int = Field(..., ge=1, le=5)


class GrievanceResponse(GrievanceBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tracking_number: str
    status: str
    priority: Optional[str] = None
    submitted_at: datetime
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    is_anonymous: bool


class GrievanceDetailResponse(GrievanceResponse):
    resolution_notes: Optional[str] = None
    satisfaction_rating: Optional[int] = None
    days_open: Optional[int] = None


class GrievanceTrackResponse(BaseModel):
    tracking_number: str
    status: str
    agency_name: Optional[str] = None
    submitted_at: datetime
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None


class FeedbackBase(BaseModel):
    agency_code: Optional[str] = Field(None, max_length=20)
    service_type: Optional[str] = Field(None, max_length=100)
    rating: int = Field(..., ge=1, le=5)
    feedback_text: Optional[str] = None
    region: Optional[str] = Field(None, max_length=100)


class FeedbackCreate(FeedbackBase):
    survey_id: Optional[str] = Field(None, max_length=50)


class FeedbackResponse(FeedbackBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    survey_id: Optional[str] = None
    submitted_at: datetime


class WhistleblowerBase(BaseModel):
    category: Optional[str] = Field(None, pattern="^(CORRUPTION|FRAUD|ABUSE|SAFETY|OTHER)$")
    agency_code: Optional[str] = Field(None, max_length=20)
    severity: Optional[str] = Field(None, pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")


class WhistleblowerCreate(WhistleblowerBase):
    content: str


class WhistleblowerResponse(WhistleblowerBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: str
    submitted_at: datetime
    acknowledged_at: Optional[datetime] = None


class WhistleblowerAcknowledgement(BaseModel):
    report_id: UUID
    message: str = "Report received securely"


class PublicKeyResponse(BaseModel):
    public_key: str
    fingerprint: str
    algorithm: str = "RSA-4096 + AES-256-GCM"


class GrievanceStats(BaseModel):
    total_grievances: int
    by_status: dict
    by_agency: dict
    by_category: dict
    avg_resolution_days: float
    satisfaction_avg: float


class AgencyScorecard(BaseModel):
    agency_code: str
    agency_name: Optional[str] = None
    total_grievances: int
    resolved_grievances: int
    resolution_rate: float
    avg_resolution_days: float
    avg_satisfaction: float
    total_feedback: int
    avg_rating: float


class FeedbackSummary(BaseModel):
    total_responses: int
    avg_rating: float
    by_service_type: dict
    by_region: dict
    rating_distribution: dict


class CategoryStats(BaseModel):
    category: str
    count: int
    avg_resolution_days: float
    satisfaction_avg: float
