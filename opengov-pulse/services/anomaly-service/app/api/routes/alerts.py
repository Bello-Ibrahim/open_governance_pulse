"""
Anomaly alerts API routes.
"""

from datetime import datetime
from typing import Optional, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User
from ogp_common.cache import cached, invalidate_cache
from ogp_common.schemas import PaginatedResponse

from app.models import AnomalyAlert
from app.api.schemas import (
    AlertCreate, AlertReview, AlertResponse, AlertDetailResponse,
    AlertStats, TrendPoint, SeverityDistribution
)

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("", response_model=PaginatedResponse[AlertResponse])
async def list_alerts(
    entity_type: Optional[str] = Query(None),
    anomaly_type: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    is_reviewed: Optional[bool] = Query(None),
    is_false_positive: Optional[bool] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List anomaly alerts with filters."""
    query = select(AnomalyAlert)

    if entity_type:
        query = query.where(AnomalyAlert.entity_type == entity_type)
    if anomaly_type:
        query = query.where(AnomalyAlert.anomaly_type == anomaly_type)
    if severity:
        query = query.where(AnomalyAlert.severity == severity)
    if is_reviewed is not None:
        query = query.where(AnomalyAlert.is_reviewed == is_reviewed)
    if is_false_positive is not None:
        query = query.where(AnomalyAlert.is_false_positive == is_false_positive)
    if date_from:
        query = query.where(AnomalyAlert.created_at >= date_from)
    if date_to:
        query = query.where(AnomalyAlert.created_at <= date_to)

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(AnomalyAlert.created_at.desc())

    alerts = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[AlertResponse.model_validate(a) for a in alerts],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/stats", response_model=AlertStats)
@cached(prefix="alerts:stats", ttl=300)
async def get_alert_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get alert statistics."""
    alerts = db.execute(select(AnomalyAlert)).scalars().all()

    by_entity_type = {}
    by_anomaly_type = {}
    by_severity = {}
    confidence_scores = []
    unreviewed = 0
    confirmed = 0
    false_positives = 0

    for alert in alerts:
        et = alert.entity_type
        by_entity_type[et] = by_entity_type.get(et, 0) + 1

        at = alert.anomaly_type
        by_anomaly_type[at] = by_anomaly_type.get(at, 0) + 1

        sev = alert.severity
        by_severity[sev] = by_severity.get(sev, 0) + 1

        if alert.confidence_score:
            confidence_scores.append(float(alert.confidence_score))

        if not alert.is_reviewed:
            unreviewed += 1
        elif alert.is_false_positive:
            false_positives += 1
        else:
            confirmed += 1

    return AlertStats(
        total_alerts=len(alerts),
        unreviewed=unreviewed,
        confirmed=confirmed,
        false_positives=false_positives,
        by_entity_type=by_entity_type,
        by_anomaly_type=by_anomaly_type,
        by_severity=by_severity,
        avg_confidence=sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0,
    )


@router.get("/trends", response_model=List[TrendPoint])
@cached(prefix="alerts:trends", ttl=600)
async def get_alert_trends(
    days: int = Query(30, ge=7, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get alert trends over time."""
    from datetime import timedelta

    cutoff = datetime.utcnow() - timedelta(days=days)

    alerts = db.execute(
        select(AnomalyAlert).where(AnomalyAlert.created_at >= cutoff)
    ).scalars().all()

    by_date = {}
    for alert in alerts:
        date_key = alert.created_at.strftime("%Y-%m-%d")
        if date_key not in by_date:
            by_date[date_key] = {"count": 0, "LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
        by_date[date_key]["count"] += 1
        by_date[date_key][alert.severity] += 1

    return [
        TrendPoint(
            period=date_key,
            count=data["count"],
            by_severity=SeverityDistribution(
                low=data["LOW"],
                medium=data["MEDIUM"],
                high=data["HIGH"],
                critical=data["CRITICAL"],
            ),
        )
        for date_key, data in sorted(by_date.items())
    ]


@router.get("/unreviewed/count")
async def get_unreviewed_count(
    severity: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get count of unreviewed alerts."""
    query = select(func.count()).where(AnomalyAlert.is_reviewed == False)

    if severity:
        query = query.where(AnomalyAlert.severity == severity)

    count = db.scalar(query)

    return {"unreviewed_count": count}


@router.get("/{alert_id}", response_model=AlertDetailResponse)
async def get_alert(
    alert_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get alert details."""
    alert = db.get(AnomalyAlert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    return AlertDetailResponse.model_validate(alert)


@router.post("/{alert_id}/review", response_model=AlertResponse)
async def review_alert(
    alert_id: UUID,
    data: AlertReview,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Mark an alert as reviewed."""
    alert = db.get(AnomalyAlert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.is_reviewed = True
    alert.is_false_positive = data.is_false_positive
    alert.reviewed_by = current_user.id
    alert.reviewed_at = datetime.utcnow()

    db.commit()
    db.refresh(alert)

    invalidate_cache("alerts:*")

    return AlertResponse.model_validate(alert)


@router.delete("/{alert_id}", status_code=204)
async def delete_alert(
    alert_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete an alert."""
    alert = db.get(AnomalyAlert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    db.delete(alert)
    db.commit()

    invalidate_cache("alerts:*")
