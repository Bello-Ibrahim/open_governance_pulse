"""
Citizen feedback API routes.
"""

from datetime import datetime, date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User
from ogp_common.cache import cached, invalidate_cache
from ogp_common.schemas import PaginatedResponse

from app.models import CitizenFeedback
from app.api.schemas import FeedbackCreate, FeedbackResponse, FeedbackSummary

router = APIRouter(prefix="/feedback", tags=["Feedback"])


@router.get("", response_model=PaginatedResponse[FeedbackResponse])
async def list_feedback(
    agency_code: Optional[str] = Query(None),
    service_type: Optional[str] = Query(None),
    min_rating: Optional[int] = Query(None, ge=1, le=5),
    max_rating: Optional[int] = Query(None, ge=1, le=5),
    region: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List citizen feedback with filters."""
    query = select(CitizenFeedback)

    if agency_code:
        query = query.where(CitizenFeedback.agency_code == agency_code)
    if service_type:
        query = query.where(CitizenFeedback.service_type == service_type)
    if min_rating:
        query = query.where(CitizenFeedback.rating >= min_rating)
    if max_rating:
        query = query.where(CitizenFeedback.rating <= max_rating)
    if region:
        query = query.where(CitizenFeedback.region == region)
    if date_from:
        query = query.where(CitizenFeedback.submitted_at >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        query = query.where(CitizenFeedback.submitted_at <= datetime.combine(date_to, datetime.max.time()))

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(CitizenFeedback.submitted_at.desc())

    feedback = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[FeedbackResponse.model_validate(f) for f in feedback],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/summary", response_model=FeedbackSummary)
@cached(prefix="feedback:summary", ttl=600)
async def get_feedback_summary(
    agency_code: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get feedback summary statistics."""
    query = select(CitizenFeedback)
    if agency_code:
        query = query.where(CitizenFeedback.agency_code == agency_code)

    feedback = db.execute(query).scalars().all()

    by_service = {}
    by_region = {}
    rating_dist = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    ratings = []

    for f in feedback:
        ratings.append(f.rating)
        rating_dist[f.rating] = rating_dist.get(f.rating, 0) + 1

        service = f.service_type or "GENERAL"
        if service not in by_service:
            by_service[service] = {"count": 0, "total_rating": 0}
        by_service[service]["count"] += 1
        by_service[service]["total_rating"] += f.rating

        region = f.region or "UNKNOWN"
        if region not in by_region:
            by_region[region] = {"count": 0, "total_rating": 0}
        by_region[region]["count"] += 1
        by_region[region]["total_rating"] += f.rating

    for service in by_service:
        by_service[service]["avg_rating"] = (
            by_service[service]["total_rating"] / by_service[service]["count"]
        )
        del by_service[service]["total_rating"]

    for region in by_region:
        by_region[region]["avg_rating"] = (
            by_region[region]["total_rating"] / by_region[region]["count"]
        )
        del by_region[region]["total_rating"]

    return FeedbackSummary(
        total_responses=len(feedback),
        avg_rating=sum(ratings) / len(ratings) if ratings else 0,
        by_service_type=by_service,
        by_region=by_region,
        rating_distribution=rating_dist,
    )


@router.get("/services")
@cached(prefix="feedback:services", ttl=3600)
async def get_service_ratings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get average ratings by service type."""
    results = db.execute(
        select(
            CitizenFeedback.service_type,
            func.avg(CitizenFeedback.rating).label("avg_rating"),
            func.count().label("count"),
        )
        .group_by(CitizenFeedback.service_type)
        .order_by(func.avg(CitizenFeedback.rating).desc())
    ).all()

    return [
        {
            "service_type": row.service_type or "GENERAL",
            "avg_rating": round(float(row.avg_rating), 2),
            "response_count": row.count,
        }
        for row in results
    ]


@router.get("/agencies")
@cached(prefix="feedback:agencies", ttl=600)
async def get_agency_ratings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get average ratings by agency."""
    results = db.execute(
        select(
            CitizenFeedback.agency_code,
            func.avg(CitizenFeedback.rating).label("avg_rating"),
            func.count().label("count"),
        )
        .where(CitizenFeedback.agency_code.isnot(None))
        .group_by(CitizenFeedback.agency_code)
        .order_by(func.avg(CitizenFeedback.rating).desc())
    ).all()

    return [
        {
            "agency_code": row.agency_code,
            "avg_rating": round(float(row.avg_rating), 2),
            "response_count": row.count,
        }
        for row in results
    ]


@router.post("", response_model=FeedbackResponse, status_code=201)
async def submit_feedback(
    data: FeedbackCreate,
    db: Session = Depends(get_db),
):
    """Submit citizen feedback (public endpoint)."""
    feedback = CitizenFeedback(**data.model_dump())
    db.add(feedback)
    db.commit()
    db.refresh(feedback)

    invalidate_cache("feedback:*")

    return FeedbackResponse.model_validate(feedback)
