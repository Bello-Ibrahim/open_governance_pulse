"""
Spending records API routes.
"""

from datetime import datetime, date
from typing import Optional, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_, extract
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User
from ogp_common.cache import cached, invalidate_cache
from ogp_common.events import EventPublisher
from ogp_common.schemas import PaginatedResponse

from app.models import Budget, SpendingRecord, Vendor
from app.api.schemas import (
    SpendingRecordCreate, SpendingRecordResponse, SpendingTrend
)

router = APIRouter(prefix="/spending", tags=["Spending"])
event_publisher = EventPublisher()


@router.get("", response_model=PaginatedResponse[SpendingRecordResponse])
async def list_spending(
    ministry_code: Optional[str] = Query(None),
    sector: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    vendor_id: Optional[UUID] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    min_amount: Optional[float] = Query(None, ge=0),
    max_amount: Optional[float] = Query(None, ge=0),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List spending records with filters."""
    query = select(SpendingRecord).join(Budget)

    if ministry_code:
        query = query.where(Budget.ministry_code == ministry_code)
    if sector:
        query = query.where(Budget.sector == sector)
    if category:
        query = query.where(SpendingRecord.category == category)
    if vendor_id:
        query = query.where(SpendingRecord.vendor_id == vendor_id)
    if date_from:
        query = query.where(SpendingRecord.spending_date >= date_from)
    if date_to:
        query = query.where(SpendingRecord.spending_date <= date_to)
    if min_amount is not None:
        query = query.where(SpendingRecord.amount >= min_amount)
    if max_amount is not None:
        query = query.where(SpendingRecord.amount <= max_amount)

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(SpendingRecord.spending_date.desc())

    records = db.execute(query).scalars().all()

    items = []
    for record in records:
        response = SpendingRecordResponse.model_validate(record)
        if record.vendor:
            response.vendor_name = record.vendor.name
        items.append(response)

    return PaginatedResponse.create(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/trends", response_model=List[SpendingTrend])
@cached(prefix="spending:trends", ttl=600)
async def get_spending_trends(
    fiscal_year: int = Query(..., ge=2000, le=2100),
    ministry_code: Optional[str] = Query(None),
    sector: Optional[str] = Query(None),
    granularity: str = Query("monthly", pattern="^(daily|weekly|monthly)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get spending trends over time."""
    query = select(SpendingRecord).join(Budget).where(
        Budget.fiscal_year == fiscal_year
    )

    if ministry_code:
        query = query.where(Budget.ministry_code == ministry_code)
    if sector:
        query = query.where(Budget.sector == sector)

    records = db.execute(query).scalars().all()

    trends = {}
    for record in records:
        if granularity == "monthly":
            period = record.spending_date.strftime("%Y-%m")
        elif granularity == "weekly":
            period = record.spending_date.strftime("%Y-W%W")
        else:
            period = record.spending_date.strftime("%Y-%m-%d")

        if period not in trends:
            trends[period] = {"total": 0, "count": 0}
        trends[period]["total"] += float(record.amount)
        trends[period]["count"] += 1

    return [
        SpendingTrend(
            period=period,
            total_amount=data["total"],
            transaction_count=data["count"],
        )
        for period, data in sorted(trends.items())
    ]


@router.get("/by-category")
@cached(prefix="spending:by_category", ttl=600)
async def get_spending_by_category(
    fiscal_year: int = Query(..., ge=2000, le=2100),
    ministry_code: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get spending breakdown by category."""
    query = (
        select(
            SpendingRecord.category,
            func.sum(SpendingRecord.amount).label("total"),
            func.count().label("count"),
        )
        .join(Budget)
        .where(Budget.fiscal_year == fiscal_year)
        .group_by(SpendingRecord.category)
    )

    if ministry_code:
        query = query.where(Budget.ministry_code == ministry_code)

    results = db.execute(query).all()

    return {
        (row.category or "UNCATEGORIZED"): {
            "total": float(row.total),
            "count": row.count,
        }
        for row in results
    }


@router.get("/top-vendors")
@cached(prefix="spending:top_vendors", ttl=600)
async def get_top_vendors(
    fiscal_year: int = Query(..., ge=2000, le=2100),
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get top vendors by spending amount."""
    results = db.execute(
        select(
            Vendor.id,
            Vendor.name,
            func.sum(SpendingRecord.amount).label("total"),
            func.count().label("count"),
        )
        .join(SpendingRecord, SpendingRecord.vendor_id == Vendor.id)
        .join(Budget, SpendingRecord.budget_id == Budget.id)
        .where(Budget.fiscal_year == fiscal_year)
        .group_by(Vendor.id, Vendor.name)
        .order_by(func.sum(SpendingRecord.amount).desc())
        .limit(limit)
    ).all()

    return [
        {
            "vendor_id": str(row.id),
            "vendor_name": row.name,
            "total_spending": float(row.total),
            "transaction_count": row.count,
        }
        for row in results
    ]


@router.post("", response_model=SpendingRecordResponse, status_code=201)
async def create_spending_record(
    data: SpendingRecordCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record a new spending transaction."""
    budget = db.get(Budget, data.budget_id)
    if not budget:
        raise HTTPException(status_code=404, detail="Budget not found")

    if data.vendor_id:
        vendor = db.get(Vendor, data.vendor_id)
        if not vendor:
            raise HTTPException(status_code=404, detail="Vendor not found")

    record = SpendingRecord(**data.model_dump())
    db.add(record)

    budget.spent_amount = (budget.spent_amount or 0) + data.amount
    budget.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(record)

    event_publisher.publish_budget_event(
        event_type="SPENDING_RECORDED",
        entity_id=str(record.id),
        payload={
            "budget_id": str(data.budget_id),
            "amount": float(data.amount),
            "category": data.category,
            "vendor_id": str(data.vendor_id) if data.vendor_id else None,
        },
    )

    invalidate_cache("spending:*")
    invalidate_cache("budgets:*")

    response = SpendingRecordResponse.model_validate(record)
    if record.vendor:
        response.vendor_name = record.vendor.name
    return response


@router.get("/{record_id}", response_model=SpendingRecordResponse)
async def get_spending_record(
    record_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get spending record details."""
    record = db.get(SpendingRecord, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Spending record not found")

    response = SpendingRecordResponse.model_validate(record)
    if record.vendor:
        response.vendor_name = record.vendor.name
    return response
