"""
Grievance management API routes.
"""

import secrets
import string
from datetime import datetime, date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User
from ogp_common.cache import cached, invalidate_cache
from ogp_common.events import EventPublisher
from ogp_common.schemas import PaginatedResponse

from app.models import Grievance
from app.api.schemas import (
    GrievanceCreate, GrievanceUpdate, GrievanceResponse, GrievanceDetailResponse,
    GrievanceTrackResponse, GrievanceStats, AgencyScorecard, GrievanceRating
)

router = APIRouter(prefix="/grievances", tags=["Grievances"])
event_publisher = EventPublisher()


def generate_tracking_number() -> str:
    """Generate a unique tracking number."""
    prefix = "GRV"
    timestamp = datetime.utcnow().strftime("%Y%m%d")
    random_part = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6))
    return f"{prefix}-{timestamp}-{random_part}"


@router.get("", response_model=PaginatedResponse[GrievanceResponse])
async def list_grievances(
    agency_code: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    region: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List grievances with filters (admin only)."""
    query = select(Grievance)

    if agency_code:
        query = query.where(Grievance.agency_code == agency_code)
    if status:
        query = query.where(Grievance.status == status)
    if category:
        query = query.where(Grievance.category == category)
    if priority:
        query = query.where(Grievance.priority == priority)
    if region:
        query = query.where(Grievance.region == region)
    if date_from:
        query = query.where(Grievance.submitted_at >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        query = query.where(Grievance.submitted_at <= datetime.combine(date_to, datetime.max.time()))

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(Grievance.submitted_at.desc())

    grievances = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[GrievanceResponse.model_validate(g) for g in grievances],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/stats", response_model=GrievanceStats)
@cached(prefix="grievances:stats", ttl=600)
async def get_grievance_stats(
    agency_code: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get grievance statistics."""
    query = select(Grievance)
    if agency_code:
        query = query.where(Grievance.agency_code == agency_code)

    grievances = db.execute(query).scalars().all()

    by_status = {}
    by_agency = {}
    by_category = {}
    resolution_days = []
    satisfaction_ratings = []

    for g in grievances:
        status = g.status or "UNKNOWN"
        by_status[status] = by_status.get(status, 0) + 1

        agency = g.agency_code
        by_agency[agency] = by_agency.get(agency, 0) + 1

        cat = g.category or "UNCATEGORIZED"
        by_category[cat] = by_category.get(cat, 0) + 1

        if g.resolved_at and g.submitted_at:
            days = (g.resolved_at - g.submitted_at).days
            resolution_days.append(days)

        if g.satisfaction_rating:
            satisfaction_ratings.append(g.satisfaction_rating)

    return GrievanceStats(
        total_grievances=len(grievances),
        by_status=by_status,
        by_agency=by_agency,
        by_category=by_category,
        avg_resolution_days=sum(resolution_days) / len(resolution_days) if resolution_days else 0,
        satisfaction_avg=sum(satisfaction_ratings) / len(satisfaction_ratings) if satisfaction_ratings else 0,
    )


@router.get("/agency-scorecard", response_model=list[AgencyScorecard])
@cached(prefix="grievances:scorecard", ttl=600)
async def get_agency_scorecard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get scorecard for all agencies based on grievance handling."""
    grievances = db.execute(select(Grievance)).scalars().all()

    agency_data = {}
    for g in grievances:
        agency = g.agency_code
        if agency not in agency_data:
            agency_data[agency] = {
                "name": g.agency_name,
                "total": 0,
                "resolved": 0,
                "resolution_days": [],
                "satisfaction": [],
            }

        agency_data[agency]["total"] += 1

        if g.status == "RESOLVED" or g.status == "CLOSED":
            agency_data[agency]["resolved"] += 1
            if g.resolved_at and g.submitted_at:
                days = (g.resolved_at - g.submitted_at).days
                agency_data[agency]["resolution_days"].append(days)

        if g.satisfaction_rating:
            agency_data[agency]["satisfaction"].append(g.satisfaction_rating)

    scorecards = []
    for agency_code, data in agency_data.items():
        scorecards.append(AgencyScorecard(
            agency_code=agency_code,
            agency_name=data["name"],
            total_grievances=data["total"],
            resolved_grievances=data["resolved"],
            resolution_rate=data["resolved"] / data["total"] * 100 if data["total"] > 0 else 0,
            avg_resolution_days=sum(data["resolution_days"]) / len(data["resolution_days"]) if data["resolution_days"] else 0,
            avg_satisfaction=sum(data["satisfaction"]) / len(data["satisfaction"]) if data["satisfaction"] else 0,
            total_feedback=0,
            avg_rating=0,
        ))

    return sorted(scorecards, key=lambda x: x.resolution_rate, reverse=True)


@router.get("/track/{tracking_number}", response_model=GrievanceTrackResponse)
async def track_grievance(
    tracking_number: str,
    db: Session = Depends(get_db),
):
    """Track a grievance by tracking number (public endpoint)."""
    grievance = db.execute(
        select(Grievance).where(Grievance.tracking_number == tracking_number)
    ).scalar_one_or_none()

    if not grievance:
        raise HTTPException(status_code=404, detail="Grievance not found")

    return GrievanceTrackResponse(
        tracking_number=grievance.tracking_number,
        status=grievance.status,
        agency_name=grievance.agency_name,
        submitted_at=grievance.submitted_at,
        acknowledged_at=grievance.acknowledged_at,
        resolved_at=grievance.resolved_at,
        resolution_notes=grievance.resolution_notes if grievance.status in ["RESOLVED", "CLOSED"] else None,
    )


@router.get("/{grievance_id}", response_model=GrievanceDetailResponse)
async def get_grievance(
    grievance_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get grievance details (admin only)."""
    grievance = db.get(Grievance, grievance_id)
    if not grievance:
        raise HTTPException(status_code=404, detail="Grievance not found")

    response = GrievanceDetailResponse.model_validate(grievance)

    if grievance.status not in ["RESOLVED", "CLOSED"] and grievance.submitted_at:
        response.days_open = (datetime.utcnow() - grievance.submitted_at).days

    return response


@router.post("", response_model=GrievanceResponse, status_code=201)
async def submit_grievance(
    data: GrievanceCreate,
    db: Session = Depends(get_db),
):
    """Submit a new grievance (public endpoint)."""
    tracking_number = generate_tracking_number()

    while db.execute(
        select(Grievance).where(Grievance.tracking_number == tracking_number)
    ).scalar_one_or_none():
        tracking_number = generate_tracking_number()

    grievance = Grievance(
        **data.model_dump(),
        tracking_number=tracking_number,
        status="SUBMITTED",
    )
    db.add(grievance)
    db.commit()
    db.refresh(grievance)

    event_publisher.publish_grievance_event(
        event_type="GRIEVANCE_SUBMITTED",
        tracking_number=tracking_number,
        payload={
            "agency_code": data.agency_code,
            "category": data.category,
            "priority": data.priority,
            "region": data.region,
        },
    )

    invalidate_cache("grievances:*")

    return GrievanceResponse.model_validate(grievance)


@router.patch("/{grievance_id}", response_model=GrievanceResponse)
async def update_grievance(
    grievance_id: UUID,
    data: GrievanceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update grievance status (admin only)."""
    grievance = db.get(Grievance, grievance_id)
    if not grievance:
        raise HTTPException(status_code=404, detail="Grievance not found")

    update_data = data.model_dump(exclude_unset=True)
    old_status = grievance.status

    for field, value in update_data.items():
        setattr(grievance, field, value)

    if data.status == "ACKNOWLEDGED" and old_status == "SUBMITTED":
        grievance.acknowledged_at = datetime.utcnow()

    if data.status in ["RESOLVED", "CLOSED"] and old_status not in ["RESOLVED", "CLOSED"]:
        grievance.resolved_at = datetime.utcnow()

    db.commit()
    db.refresh(grievance)

    if data.status and data.status != old_status:
        event_publisher.publish_grievance_event(
            event_type="GRIEVANCE_STATUS_CHANGED",
            tracking_number=grievance.tracking_number,
            payload={
                "old_status": old_status,
                "new_status": data.status,
            },
        )

    invalidate_cache("grievances:*")

    return GrievanceResponse.model_validate(grievance)


@router.post("/{grievance_id}/rate", response_model=GrievanceDetailResponse)
async def rate_grievance_resolution(
    grievance_id: UUID,
    data: GrievanceRating,
    db: Session = Depends(get_db),
):
    """Rate the resolution of a grievance (public endpoint)."""
    grievance = db.get(Grievance, grievance_id)
    if not grievance:
        raise HTTPException(status_code=404, detail="Grievance not found")

    if grievance.status not in ["RESOLVED", "CLOSED"]:
        raise HTTPException(
            status_code=400,
            detail="Cannot rate unresolved grievance",
        )

    if grievance.satisfaction_rating:
        raise HTTPException(
            status_code=400,
            detail="Grievance already rated",
        )

    grievance.satisfaction_rating = data.satisfaction_rating
    db.commit()
    db.refresh(grievance)

    invalidate_cache("grievances:*")

    return GrievanceDetailResponse.model_validate(grievance)
