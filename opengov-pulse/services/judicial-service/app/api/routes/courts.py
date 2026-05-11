"""
Court management API routes.
"""

from datetime import datetime, date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User
from ogp_common.cache import cached, invalidate_cache
from ogp_common.schemas import PaginatedResponse

from app.models import Court, Case
from app.api.schemas import (
    CourtCreate, CourtUpdate, CourtResponse, CourtDetailResponse,
    CourtMetrics, CaseSummaryResponse
)

router = APIRouter(prefix="/courts", tags=["Courts"])


@router.get("", response_model=PaginatedResponse[CourtResponse])
async def list_courts(
    court_type: Optional[str] = Query(None),
    location: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List courts with filters."""
    query = select(Court)

    if court_type:
        query = query.where(Court.court_type == court_type)
    if location:
        query = query.where(Court.location.ilike(f"%{location}%"))
    if search:
        query = query.where(Court.name.ilike(f"%{search}%"))

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(Court.name)

    courts = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[CourtResponse.model_validate(c) for c in courts],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/types")
@cached(prefix="courts:types", ttl=3600)
async def get_court_types(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get list of court types with counts."""
    results = db.execute(
        select(
            Court.court_type,
            func.count().label("count"),
            func.sum(Court.pending_cases).label("pending"),
        )
        .group_by(Court.court_type)
        .order_by(func.count().desc())
    ).all()

    return [
        {
            "court_type": row.court_type or "UNCLASSIFIED",
            "count": row.count,
            "total_pending": row.pending or 0,
        }
        for row in results
    ]


@router.get("/performance-ranking")
@cached(prefix="courts:performance", ttl=600)
async def get_performance_ranking(
    court_type: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get courts ranked by disposal efficiency."""
    query = (
        select(Court)
        .where(Court.avg_disposal_days.isnot(None))
    )

    if court_type:
        query = query.where(Court.court_type == court_type)

    query = query.order_by(Court.avg_disposal_days).limit(limit)

    courts = db.execute(query).scalars().all()

    return [
        {
            "id": str(c.id),
            "name": c.name,
            "court_type": c.court_type,
            "avg_disposal_days": float(c.avg_disposal_days),
            "pending_cases": c.pending_cases,
            "judges_count": c.judges_count,
        }
        for c in courts
    ]


@router.get("/{court_id}", response_model=CourtDetailResponse)
async def get_court(
    court_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get court details with performance metrics."""
    court = db.get(Court, court_id)
    if not court:
        raise HTTPException(status_code=404, detail="Court not found")

    recent_cases = db.execute(
        select(Case)
        .where(Case.court_id == court_id)
        .order_by(Case.filing_date.desc().nullslast())
        .limit(10)
    ).scalars().all()

    case_stats = db.execute(
        select(
            Case.status,
            func.count().label("count"),
        )
        .where(Case.court_id == court_id)
        .group_by(Case.status)
    ).all()

    decided = sum(r.count for r in case_stats if r.status == "DECIDED")
    total = sum(r.count for r in case_stats)

    performance_metrics = {
        "by_status": {r.status: r.count for r in case_stats},
        "total_cases": total,
        "clearance_rate": decided / total * 100 if total > 0 else 0,
        "cases_per_judge": total / court.judges_count if court.judges_count else 0,
    }

    response = CourtDetailResponse.model_validate(court)
    response.recent_cases = [CaseSummaryResponse.model_validate(c) for c in recent_cases]
    response.performance_metrics = performance_metrics

    return response


@router.get("/{court_id}/metrics", response_model=CourtMetrics)
async def get_court_metrics(
    court_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get detailed performance metrics for a court."""
    court = db.get(Court, court_id)
    if not court:
        raise HTTPException(status_code=404, detail="Court not found")

    status_stats = db.execute(
        select(Case.status, func.count().label("count"))
        .where(Case.court_id == court_id)
        .group_by(Case.status)
    ).all()

    type_stats = db.execute(
        select(Case.case_type, func.count().label("count"))
        .where(Case.court_id == court_id)
        .group_by(Case.case_type)
    ).all()

    by_status = {r.status: r.count for r in status_stats}
    total = sum(by_status.values())
    pending = by_status.get("PENDING", 0) + by_status.get("HEARING", 0)
    decided = by_status.get("DECIDED", 0)

    return CourtMetrics(
        court_id=court_id,
        court_name=court.name,
        total_cases=total,
        pending_cases=pending,
        decided_cases=decided,
        avg_disposal_days=float(court.avg_disposal_days) if court.avg_disposal_days else 0,
        clearance_rate=decided / total * 100 if total > 0 else 0,
        by_case_type={r.case_type or "UNKNOWN": r.count for r in type_stats},
    )


@router.post("", response_model=CourtResponse, status_code=201)
async def create_court(
    data: CourtCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Register a new court."""
    court = Court(**data.model_dump())
    db.add(court)
    db.commit()
    db.refresh(court)

    invalidate_cache("courts:*")

    return CourtResponse.model_validate(court)


@router.patch("/{court_id}", response_model=CourtResponse)
async def update_court(
    court_id: UUID,
    data: CourtUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update court information."""
    court = db.get(Court, court_id)
    if not court:
        raise HTTPException(status_code=404, detail="Court not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(court, field, value)

    db.commit()
    db.refresh(court)

    invalidate_cache("courts:*")

    return CourtResponse.model_validate(court)
