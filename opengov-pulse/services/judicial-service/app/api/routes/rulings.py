"""
Ruling management API routes.
"""

from datetime import date
from typing import Optional, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User
from ogp_common.cache import cached, invalidate_cache
from ogp_common.events import EventPublisher
from ogp_common.schemas import PaginatedResponse

from app.models import Case, Ruling
from app.api.schemas import (
    RulingCreate, RulingUpdate, RulingResponse, RulingDetailResponse,
    CaseSummaryResponse
)

router = APIRouter(prefix="/rulings", tags=["Rulings"])
event_publisher = EventPublisher()


@router.get("", response_model=PaginatedResponse[RulingResponse])
async def list_rulings(
    case_id: Optional[UUID] = Query(None),
    outcome: Optional[str] = Query(None),
    precedent_only: bool = Query(False),
    topic: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List rulings with filters."""
    query = select(Ruling)

    if case_id:
        query = query.where(Ruling.case_id == case_id)
    if outcome:
        query = query.where(Ruling.outcome == outcome)
    if precedent_only:
        query = query.where(Ruling.precedent_flag == True)
    if topic:
        query = query.where(Ruling.topic_tags.contains([topic]))
    if date_from:
        query = query.where(Ruling.ruling_date >= date_from)
    if date_to:
        query = query.where(Ruling.ruling_date <= date_to)
    if search:
        query = query.where(Ruling.summary.ilike(f"%{search}%"))

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(Ruling.ruling_date.desc())

    rulings = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[RulingResponse.model_validate(r) for r in rulings],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/precedents")
@cached(prefix="rulings:precedents", ttl=3600)
async def get_precedent_rulings(
    topic: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get rulings marked as precedents."""
    query = select(Ruling, Case).join(Case).where(Ruling.precedent_flag == True)

    if topic:
        query = query.where(Ruling.topic_tags.contains([topic]))

    query = query.order_by(Ruling.ruling_date.desc()).limit(limit)

    results = db.execute(query).all()

    return [
        {
            "id": str(ruling.id),
            "case_number": case.case_number,
            "case_title": case.title,
            "ruling_date": ruling.ruling_date.isoformat(),
            "outcome": ruling.outcome,
            "summary": ruling.summary,
            "topic_tags": ruling.topic_tags,
            "full_text_url": ruling.full_text_url,
        }
        for ruling, case in results
    ]


@router.get("/topics")
@cached(prefix="rulings:topics", ttl=3600)
async def get_ruling_topics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get list of ruling topics with counts."""
    rulings = db.execute(select(Ruling.topic_tags)).scalars().all()

    topic_counts = {}
    for tags in rulings:
        if tags:
            for tag in tags:
                topic_counts[tag] = topic_counts.get(tag, 0) + 1

    return sorted(
        [{"topic": t, "count": c} for t, c in topic_counts.items()],
        key=lambda x: x["count"],
        reverse=True,
    )


@router.get("/outcomes")
@cached(prefix="rulings:outcomes", ttl=600)
async def get_outcome_stats(
    case_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get ruling outcome statistics."""
    query = select(Ruling, Case).join(Case)

    if case_type:
        query = query.where(Case.case_type == case_type)

    results = db.execute(query).all()

    by_outcome = {}
    by_case_type = {}

    for ruling, case in results:
        outcome = ruling.outcome or "UNKNOWN"
        by_outcome[outcome] = by_outcome.get(outcome, 0) + 1

        ct = case.case_type or "UNKNOWN"
        if ct not in by_case_type:
            by_case_type[ct] = {}
        by_case_type[ct][outcome] = by_case_type[ct].get(outcome, 0) + 1

    return {
        "total_rulings": len(results),
        "by_outcome": by_outcome,
        "by_case_type": by_case_type,
    }


@router.get("/{ruling_id}", response_model=RulingDetailResponse)
async def get_ruling(
    ruling_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get ruling details."""
    ruling = db.get(Ruling, ruling_id)
    if not ruling:
        raise HTTPException(status_code=404, detail="Ruling not found")

    response = RulingDetailResponse.model_validate(ruling)

    if ruling.case:
        response.case = CaseSummaryResponse.model_validate(ruling.case)

    return response


@router.post("", response_model=RulingResponse, status_code=201)
async def create_ruling(
    data: RulingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record a new ruling."""
    case = db.get(Case, data.case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    ruling_data = data.model_dump()
    ruling_data["topic_tags"] = ruling_data.get("topic_tags") or []

    ruling = Ruling(**ruling_data)
    db.add(ruling)

    case.status = "DECIDED"
    case.decision_date = data.ruling_date
    if case.filing_date:
        case.days_pending = (data.ruling_date - case.filing_date).days

    db.commit()
    db.refresh(ruling)

    event_publisher.publish_budget_event(
        event_type="RULING_ISSUED",
        entity_id=str(ruling.id),
        payload={
            "case_id": str(case.id),
            "case_number": case.case_number,
            "outcome": ruling.outcome,
            "precedent_flag": ruling.precedent_flag,
        },
    )

    invalidate_cache("rulings:*")
    invalidate_cache("cases:*")

    return RulingResponse.model_validate(ruling)


@router.patch("/{ruling_id}", response_model=RulingResponse)
async def update_ruling(
    ruling_id: UUID,
    data: RulingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update ruling details."""
    ruling = db.get(Ruling, ruling_id)
    if not ruling:
        raise HTTPException(status_code=404, detail="Ruling not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(ruling, field, value)

    db.commit()
    db.refresh(ruling)

    invalidate_cache("rulings:*")

    return RulingResponse.model_validate(ruling)
