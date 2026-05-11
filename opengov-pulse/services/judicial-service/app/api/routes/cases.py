"""
Case management API routes.
"""

from datetime import datetime, date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User
from ogp_common.cache import cached, invalidate_cache
from ogp_common.events import EventPublisher
from ogp_common.schemas import PaginatedResponse

from app.models import Court, Case, Ruling
from app.api.schemas import (
    CaseCreate, CaseUpdate, CaseResponse, CaseDetailResponse,
    CaseSummaryResponse, CaseAgeDistribution, CourtResponse, RulingResponse
)

router = APIRouter(prefix="/cases", tags=["Cases"])
event_publisher = EventPublisher()


@router.get("", response_model=PaginatedResponse[CaseResponse])
async def list_cases(
    court_id: Optional[UUID] = Query(None),
    case_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    judge_name: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List cases with filters."""
    query = select(Case)

    if court_id:
        query = query.where(Case.court_id == court_id)
    if case_type:
        query = query.where(Case.case_type == case_type)
    if status:
        query = query.where(Case.status == status)
    if judge_name:
        query = query.where(Case.judge_name.ilike(f"%{judge_name}%"))
    if search:
        query = query.where(
            or_(
                Case.case_number.ilike(f"%{search}%"),
                Case.title.ilike(f"%{search}%"),
            )
        )
    if date_from:
        query = query.where(Case.filing_date >= date_from)
    if date_to:
        query = query.where(Case.filing_date <= date_to)

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(Case.filing_date.desc().nullslast())

    cases = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[CaseResponse.model_validate(c) for c in cases],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/stats")
@cached(prefix="cases:stats", ttl=600)
async def get_case_stats(
    court_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get case statistics."""
    query = select(Case)
    if court_type:
        query = query.join(Court).where(Court.court_type == court_type)

    cases = db.execute(query).scalars().all()

    by_status = {}
    by_type = {}
    total_days = []

    for case in cases:
        status = case.status or "UNKNOWN"
        by_status[status] = by_status.get(status, 0) + 1

        case_type = case.case_type or "UNKNOWN"
        by_type[case_type] = by_type.get(case_type, 0) + 1

        if case.days_pending:
            total_days.append(case.days_pending)

    court_count = db.scalar(select(func.count()).select_from(Court))
    pending = by_status.get("PENDING", 0) + by_status.get("HEARING", 0)
    decided = by_status.get("DECIDED", 0)

    return {
        "total_courts": court_count,
        "total_cases": len(cases),
        "pending_cases": pending,
        "decided_cases": decided,
        "avg_disposal_days": sum(total_days) / len(total_days) if total_days else 0,
        "by_court_type": {},
        "by_case_type": by_type,
        "by_status": by_status,
    }


@router.get("/age-distribution", response_model=CaseAgeDistribution)
@cached(prefix="cases:age_distribution", ttl=600)
async def get_case_age_distribution(
    court_id: Optional[UUID] = Query(None),
    case_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get distribution of pending case ages."""
    query = select(Case).where(
        Case.status.in_(["PENDING", "HEARING", "RESERVED"])
    )

    if court_id:
        query = query.where(Case.court_id == court_id)
    if case_type:
        query = query.where(Case.case_type == case_type)

    cases = db.execute(query).scalars().all()

    distribution = {
        "range_0_30": 0,
        "range_31_90": 0,
        "range_91_180": 0,
        "range_181_365": 0,
        "range_over_365": 0,
    }

    today = date.today()
    for case in cases:
        if case.filing_date:
            days = (today - case.filing_date).days
            if days <= 30:
                distribution["range_0_30"] += 1
            elif days <= 90:
                distribution["range_31_90"] += 1
            elif days <= 180:
                distribution["range_91_180"] += 1
            elif days <= 365:
                distribution["range_181_365"] += 1
            else:
                distribution["range_over_365"] += 1

    return CaseAgeDistribution(**distribution)


@router.get("/upcoming-hearings")
async def get_upcoming_hearings(
    court_id: Optional[UUID] = Query(None),
    days_ahead: int = Query(7, ge=1, le=30),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get cases with upcoming hearings."""
    today = date.today()
    end_date = date.today()
    end_date = date(today.year, today.month, today.day)

    from datetime import timedelta
    end_date = today + timedelta(days=days_ahead)

    query = (
        select(Case)
        .where(
            and_(
                Case.next_hearing_date >= today,
                Case.next_hearing_date <= end_date,
            )
        )
    )

    if court_id:
        query = query.where(Case.court_id == court_id)

    query = query.order_by(Case.next_hearing_date).limit(limit)

    cases = db.execute(query).scalars().all()

    return [
        {
            "id": str(c.id),
            "case_number": c.case_number,
            "title": c.title,
            "court_id": str(c.court_id),
            "judge_name": c.judge_name,
            "next_hearing_date": c.next_hearing_date.isoformat() if c.next_hearing_date else None,
            "case_type": c.case_type,
        }
        for c in cases
    ]


@router.get("/{case_id}", response_model=CaseDetailResponse)
async def get_case(
    case_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get case details with rulings."""
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    rulings = db.execute(
        select(Ruling)
        .where(Ruling.case_id == case_id)
        .order_by(Ruling.ruling_date.desc())
    ).scalars().all()

    response = CaseDetailResponse.model_validate(case)

    if case.court:
        response.court = CourtResponse.model_validate(case.court)

    response.rulings = [RulingResponse.model_validate(r) for r in rulings]

    return response


@router.post("", response_model=CaseResponse, status_code=201)
async def create_case(
    data: CaseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """File a new case."""
    existing = db.execute(
        select(Case).where(Case.case_number == data.case_number)
    ).scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=400,
            detail=f"Case {data.case_number} already exists",
        )

    court = db.get(Court, data.court_id)
    if not court:
        raise HTTPException(status_code=404, detail="Court not found")

    case = Case(**data.model_dump(), status="PENDING")
    db.add(case)

    court.pending_cases += 1

    db.commit()
    db.refresh(case)

    event_publisher.publish_budget_event(
        event_type="CASE_FILED",
        entity_id=str(case.id),
        payload={
            "case_number": case.case_number,
            "court_id": str(case.court_id),
            "case_type": case.case_type,
        },
    )

    invalidate_cache("cases:*")

    return CaseResponse.model_validate(case)


@router.patch("/{case_id}", response_model=CaseResponse)
async def update_case(
    case_id: UUID,
    data: CaseUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update case status/details."""
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    update_data = data.model_dump(exclude_unset=True)
    old_status = case.status

    for field, value in update_data.items():
        setattr(case, field, value)

    if case.filing_date:
        case.days_pending = (date.today() - case.filing_date).days

    if data.status == "DECIDED" and old_status != "DECIDED":
        court = db.get(Court, case.court_id)
        if court and court.pending_cases > 0:
            court.pending_cases -= 1

    db.commit()
    db.refresh(case)

    if data.status and data.status != old_status:
        event_publisher.publish_budget_event(
            event_type="CASE_STATUS_CHANGED",
            entity_id=str(case.id),
            payload={
                "case_number": case.case_number,
                "old_status": old_status,
                "new_status": data.status,
            },
        )

    invalidate_cache("cases:*")

    return CaseResponse.model_validate(case)
