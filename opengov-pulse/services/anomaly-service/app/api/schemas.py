"""
Pydantic schemas for Anomaly Service API.
"""

from datetime import datetime
from decimal import Decimal
from typing import Optional, List, Dict, Any
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


class AlertBase(BaseModel):
    entity_type: str = Field(..., max_length=50)
    entity_id: UUID
    anomaly_type: str = Field(..., max_length=100)
    severity: str = Field(..., pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")


class AlertCreate(AlertBase):
    confidence_score: Optional[Decimal] = Field(None, ge=0, le=1)
    description: Optional[str] = None
    detection_method: Optional[str] = Field(None, max_length=50)


class AlertReview(BaseModel):
    is_false_positive: bool
    notes: Optional[str] = None


class AlertResponse(AlertBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    confidence_score: Optional[Decimal] = None
    description: Optional[str] = None
    ai_explanation: Optional[str] = None
    detection_method: Optional[str] = None
    is_reviewed: bool
    is_false_positive: Optional[bool] = None
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime


class AlertDetailResponse(AlertResponse):
    entity_details: Optional[Dict[str, Any]] = None


class DetectionRequest(BaseModel):
    entity_type: str = Field(..., pattern="^(PROCUREMENT|SPENDING|VENDOR|ALL)$")
    fiscal_year: Optional[int] = Field(None, ge=2000, le=2100)
    ministry_code: Optional[str] = None
    include_explanations: bool = True


class DetectionResult(BaseModel):
    total_detected: int
    by_type: Dict[str, int]
    by_severity: Dict[str, int]
    alerts_created: int


class AlertStats(BaseModel):
    total_alerts: int
    unreviewed: int
    confirmed: int
    false_positives: int
    by_entity_type: Dict[str, int]
    by_anomaly_type: Dict[str, int]
    by_severity: Dict[str, int]
    avg_confidence: float


class SeverityDistribution(BaseModel):
    low: int
    medium: int
    high: int
    critical: int


class TrendPoint(BaseModel):
    period: str
    count: int
    by_severity: SeverityDistribution
