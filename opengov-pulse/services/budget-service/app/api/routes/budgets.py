"""
Budget management API routes.
"""

from datetime import datetime
from typing import Optional, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User
from ogp_common.cache import cached, invalidate_cache
from ogp_common.events import EventPublisher
from ogp_common.schemas import PaginatedResponse, PaginationParams

from app.models import Budget, SpendingRecord
from app.api.schemas import (
    BudgetCreate, BudgetUpdate, BudgetResponse, BudgetDetailResponse,
    BudgetSummary, SpendingRecordResponse
)

router = APIRouter(prefix="/budgets", tags=["Budgets"])
event_publisher = EventPublisher()


@router.get("", response_model=PaginatedResponse[BudgetResponse])
@cached(prefix="budgets:list", ttl=300)
async def list_budgets(
    fiscal_year: Optional[int] = Query(None, ge=2000, le=2100),
    sector: Optional[str] = Query(None),
    ministry_code: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List budgets with optional filters."""
    query = select(Budget)

    if fiscal_year:
        query = query.where(Budget.fiscal_year == fiscal_year)
    if sector:
        query = query.where(Budget.sector == sector)
    if ministry_code:
        query = query.where(Budget.ministry_code == ministry_code)

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(Budget.ministry_name)

    budgets = db.execute(query).scalars().all()

    items = []
    for budget in budgets:
        response = BudgetResponse.model_validate(budget)
        response.utilization_rate = response.computed_utilization_rate
        items.append(response)

    return PaginatedResponse.create(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/summary", response_model=BudgetSummary)
@cached(prefix="budgets:summary", ttl=600)
async def get_budget_summary(
    fiscal_year: int = Query(..., ge=2000, le=2100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get aggregated budget summary for a fiscal year."""
    budgets = db.execute(
        select(Budget).where(Budget.fiscal_year == fiscal_year)
    ).scalars().all()

    total_allocated = sum(b.allocated_amount for b in budgets)
    total_spent = sum(b.spent_amount for b in budgets)

    by_sector = {}
    by_ministry = {}

    for budget in budgets:
        sector = budget.sector or "UNCLASSIFIED"
        if sector not in by_sector:
            by_sector[sector] = {"allocated": 0, "spent": 0}
        by_sector[sector]["allocated"] += float(budget.allocated_amount)
        by_sector[sector]["spent"] += float(budget.spent_amount)

        ministry = budget.ministry_code
        if ministry not in by_ministry:
            by_ministry[ministry] = {
                "name": budget.ministry_name,
                "allocated": 0,
                "spent": 0,
            }
        by_ministry[ministry]["allocated"] += float(budget.allocated_amount)
        by_ministry[ministry]["spent"] += float(budget.spent_amount)

    return BudgetSummary(
        total_allocated=total_allocated,
        total_spent=total_spent,
        utilization_rate=float(total_spent / total_allocated * 100) if total_allocated > 0 else 0,
        by_sector=by_sector,
        by_ministry=by_ministry,
    )


@router.get("/{budget_id}", response_model=BudgetDetailResponse)
async def get_budget(
    budget_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get detailed budget information."""
    budget = db.get(Budget, budget_id)
    if not budget:
        raise HTTPException(status_code=404, detail="Budget not found")

    recent_spending = db.execute(
        select(SpendingRecord)
        .where(SpendingRecord.budget_id == budget_id)
        .order_by(SpendingRecord.spending_date.desc())
        .limit(10)
    ).scalars().all()

    spending_by_category = db.execute(
        select(
            SpendingRecord.category,
            func.sum(SpendingRecord.amount).label("total"),
            func.count().label("count"),
        )
        .where(SpendingRecord.budget_id == budget_id)
        .group_by(SpendingRecord.category)
    ).all()

    spending_summary = {
        row.category or "UNCATEGORIZED": {
            "total": float(row.total),
            "count": row.count,
        }
        for row in spending_by_category
    }

    response = BudgetDetailResponse.model_validate(budget)
    response.utilization_rate = response.computed_utilization_rate
    response.spending_summary = spending_summary
    response.recent_spending = [
        SpendingRecordResponse.model_validate(s) for s in recent_spending
    ]

    return response


@router.post("", response_model=BudgetResponse, status_code=201)
async def create_budget(
    data: BudgetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new budget allocation."""
    existing = db.execute(
        select(Budget).where(
            and_(
                Budget.fiscal_year == data.fiscal_year,
                Budget.ministry_code == data.ministry_code,
            )
        )
    ).scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=400,
            detail=f"Budget already exists for {data.ministry_code} in FY{data.fiscal_year}",
        )

    budget = Budget(**data.model_dump())
    db.add(budget)
    db.commit()
    db.refresh(budget)

    event_publisher.publish_budget_event(
        event_type="BUDGET_CREATED",
        entity_id=str(budget.id),
        payload={
            "fiscal_year": budget.fiscal_year,
            "ministry_code": budget.ministry_code,
            "allocated_amount": float(budget.allocated_amount),
        },
    )

    invalidate_cache("budgets:*")

    response = BudgetResponse.model_validate(budget)
    response.utilization_rate = 0.0
    return response


@router.patch("/{budget_id}", response_model=BudgetResponse)
async def update_budget(
    budget_id: UUID,
    data: BudgetUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update budget allocation."""
    budget = db.get(Budget, budget_id)
    if not budget:
        raise HTTPException(status_code=404, detail="Budget not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(budget, field, value)

    budget.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(budget)

    event_publisher.publish_budget_event(
        event_type="BUDGET_UPDATED",
        entity_id=str(budget.id),
        payload=update_data,
    )

    invalidate_cache("budgets:*")

    response = BudgetResponse.model_validate(budget)
    response.utilization_rate = response.computed_utilization_rate
    return response


@router.get("/{budget_id}/spending", response_model=PaginatedResponse[SpendingRecordResponse])
async def get_budget_spending(
    budget_id: UUID,
    category: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get spending records for a specific budget."""
    budget = db.get(Budget, budget_id)
    if not budget:
        raise HTTPException(status_code=404, detail="Budget not found")

    query = select(SpendingRecord).where(SpendingRecord.budget_id == budget_id)

    if category:
        query = query.where(SpendingRecord.category == category)
    if date_from:
        query = query.where(SpendingRecord.spending_date >= date_from)
    if date_to:
        query = query.where(SpendingRecord.spending_date <= date_to)

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(SpendingRecord.spending_date.desc())

    records = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[SpendingRecordResponse.model_validate(r) for r in records],
        total=total,
        page=page,
        page_size=page_size,
    )
