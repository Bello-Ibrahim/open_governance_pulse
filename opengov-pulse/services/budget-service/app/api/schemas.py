"""
Pydantic schemas for Budget Service API.
"""

from datetime import datetime, date
from decimal import Decimal
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


class BudgetBase(BaseModel):
    fiscal_year: int = Field(..., ge=2000, le=2100)
    ministry_code: str = Field(..., max_length=20)
    ministry_name: str = Field(..., max_length=255)
    allocated_amount: Decimal = Field(..., ge=0)
    sector: Optional[str] = Field(None, max_length=50)


class BudgetCreate(BudgetBase):
    pass


class BudgetUpdate(BaseModel):
    allocated_amount: Optional[Decimal] = Field(None, ge=0)
    spent_amount: Optional[Decimal] = Field(None, ge=0)
    sector: Optional[str] = Field(None, max_length=50)


class BudgetResponse(BudgetBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    spent_amount: Decimal
    created_at: datetime
    updated_at: Optional[datetime] = None
    utilization_rate: Optional[float] = None

    @property
    def computed_utilization_rate(self) -> float:
        if self.allocated_amount > 0:
            return float(self.spent_amount / self.allocated_amount * 100)
        return 0.0


class BudgetDetailResponse(BudgetResponse):
    spending_summary: Optional[dict] = None
    recent_spending: Optional[List["SpendingRecordResponse"]] = None


class SpendingRecordBase(BaseModel):
    amount: Decimal = Field(..., ge=0)
    description: Optional[str] = None
    category: Optional[str] = Field(None, max_length=100)
    spending_date: date
    source_document: Optional[str] = None


class SpendingRecordCreate(SpendingRecordBase):
    budget_id: UUID
    vendor_id: Optional[UUID] = None


class SpendingRecordResponse(SpendingRecordBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    budget_id: UUID
    vendor_id: Optional[UUID] = None
    created_at: datetime
    vendor_name: Optional[str] = None


class VendorBase(BaseModel):
    name: str = Field(..., max_length=255)
    registration_number: Optional[str] = Field(None, max_length=100)
    address: Optional[str] = None


class VendorCreate(VendorBase):
    pass


class VendorUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=255)
    address: Optional[str] = None
    performance_rating: Optional[Decimal] = Field(None, ge=0, le=5)


class VendorResponse(VendorBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    total_contracts: int
    total_value: Decimal
    performance_rating: Optional[Decimal] = None
    flags: List[str] = []
    created_at: datetime


class VendorDetailResponse(VendorResponse):
    recent_contracts: Optional[List["ProcurementSummary"]] = None
    spending_by_ministry: Optional[dict] = None


class ProcurementBase(BaseModel):
    tender_number: str = Field(..., max_length=100)
    title: str
    ministry_code: Optional[str] = Field(None, max_length=20)
    estimated_value: Optional[Decimal] = Field(None, ge=0)
    procurement_method: Optional[str] = Field(None, max_length=50)


class ProcurementCreate(ProcurementBase):
    publication_date: Optional[date] = None
    closing_date: Optional[date] = None


class ProcurementUpdate(BaseModel):
    status: Optional[str] = Field(None, max_length=50)
    contract_value: Optional[Decimal] = Field(None, ge=0)
    award_date: Optional[date] = None
    bidders_count: Optional[int] = Field(None, ge=0)
    winner_vendor_id: Optional[UUID] = None


class ProcurementResponse(ProcurementBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    contract_value: Optional[Decimal] = None
    status: str
    publication_date: Optional[date] = None
    closing_date: Optional[date] = None
    award_date: Optional[date] = None
    bidders_count: Optional[int] = None
    winner_vendor_id: Optional[UUID] = None
    anomaly_flags: List[str] = []
    created_at: datetime


class ProcurementSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tender_number: str
    title: str
    contract_value: Optional[Decimal] = None
    status: str


class ProcurementDetailResponse(ProcurementResponse):
    winner_vendor: Optional[VendorResponse] = None
    value_variance: Optional[float] = None


class BudgetSummary(BaseModel):
    total_allocated: Decimal
    total_spent: Decimal
    utilization_rate: float
    by_sector: dict
    by_ministry: dict


class SpendingTrend(BaseModel):
    period: str
    total_amount: Decimal
    transaction_count: int


class ProcurementStats(BaseModel):
    total_tenders: int
    total_value: Decimal
    by_status: dict
    by_method: dict
    avg_bidders: float
    single_bidder_percentage: float


BudgetDetailResponse.model_rebuild()
VendorDetailResponse.model_rebuild()
