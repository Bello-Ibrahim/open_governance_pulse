"""
Common Pydantic schemas shared across services.
"""

from datetime import datetime
from typing import Optional, List, Generic, TypeVar, Any
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


T = TypeVar("T")


class PaginationParams(BaseModel):
    page: int = Field(default=1, ge=1, description="Page number")
    page_size: int = Field(default=20, ge=1, le=100, description="Items per page")
    sort_by: Optional[str] = Field(default=None, description="Sort field")
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$")

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int

    @classmethod
    def create(
        cls,
        items: List[T],
        total: int,
        page: int,
        page_size: int,
    ) -> "PaginatedResponse[T]":
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=(total + page_size - 1) // page_size,
        )


class BaseEntitySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: Optional[datetime] = None


class AuditInfo(BaseModel):
    created_at: datetime
    created_by: Optional[str] = None
    updated_at: Optional[datetime] = None
    updated_by: Optional[str] = None


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None
    code: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    timestamp: datetime
    checks: dict = {}


class FilterParams(BaseModel):
    search: Optional[str] = Field(default=None, description="Search term")
    status: Optional[str] = Field(default=None, description="Status filter")
    sector: Optional[str] = Field(default=None, description="Sector filter")
    date_from: Optional[datetime] = Field(default=None, description="Start date")
    date_to: Optional[datetime] = Field(default=None, description="End date")


class SectorEnum:
    HEALTH = "HEALTH"
    EDUCATION = "EDUCATION"
    DEFENSE = "DEFENSE"
    INFRASTRUCTURE = "INFRASTRUCTURE"
    AGRICULTURE = "AGRICULTURE"
    FINANCE = "FINANCE"
    JUSTICE = "JUSTICE"
    TRANSPORT = "TRANSPORT"
    ENERGY = "ENERGY"
    ENVIRONMENT = "ENVIRONMENT"
    OTHER = "OTHER"

    @classmethod
    def values(cls) -> List[str]:
        return [v for k, v in vars(cls).items() if not k.startswith("_") and isinstance(v, str)]


class StatusEnum:
    DRAFT = "DRAFT"
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


class SeverityEnum:
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

    @classmethod
    def values(cls) -> List[str]:
        return ["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class GeoLocation(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    region: Optional[str] = None
    district: Optional[str] = None
    address: Optional[str] = None


class MoneyAmount(BaseModel):
    amount: float = Field(ge=0)
    currency: str = Field(default="NGN", max_length=3)

    def __str__(self) -> str:
        return f"{self.currency} {self.amount:,.2f}"


class DateRange(BaseModel):
    start_date: datetime
    end_date: datetime

    def validate_range(self) -> bool:
        return self.start_date <= self.end_date
