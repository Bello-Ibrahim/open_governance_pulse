"""
Encrypted whistleblower channel API routes.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User, require_role
from ogp_common.cache import invalidate_cache
from ogp_common.events import EventPublisher
from ogp_common.schemas import PaginatedResponse

from app.models import WhistleblowerReport
from app.encryption import get_encryption, get_public_key, WhistleblowerEncryption
from app.api.schemas import (
    WhistleblowerCreate, WhistleblowerResponse,
    WhistleblowerAcknowledgement, PublicKeyResponse
)

router = APIRouter(prefix="/whistleblower", tags=["Whistleblower"])
event_publisher = EventPublisher()


@router.get("/public-key", response_model=PublicKeyResponse)
async def get_whistleblower_public_key():
    """
    Get the public key for encrypting whistleblower reports.
    Use this key to encrypt your report before submission.
    """
    public_key = get_public_key()
    fingerprint = WhistleblowerEncryption.get_key_fingerprint(public_key)

    return PublicKeyResponse(
        public_key=public_key,
        fingerprint=fingerprint,
        algorithm="RSA-4096 + AES-256-GCM",
    )


@router.post("", response_model=WhistleblowerAcknowledgement, status_code=201)
async def submit_whistleblower_report(
    data: WhistleblowerCreate,
    db: Session = Depends(get_db),
):
    """
    Submit an encrypted whistleblower report.

    Your report content is encrypted end-to-end using the public key.
    No personally identifiable information is stored or logged.
    Only authorized case officers with the private key can decrypt reports.
    """
    encryption = get_encryption()

    encrypted_content = encryption.encrypt_for_storage(data.content)
    fingerprint = WhistleblowerEncryption.get_key_fingerprint(get_public_key())

    report = WhistleblowerReport(
        encrypted_content=encrypted_content,
        category=data.category,
        agency_code=data.agency_code,
        severity=data.severity,
        status="RECEIVED",
        public_key_fingerprint=fingerprint,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    event_publisher.publish_anomaly_detected(
        entity_type="WHISTLEBLOWER",
        entity_id=str(report.id),
        anomaly_type="WHISTLEBLOWER_REPORT",
        severity=data.severity or "MEDIUM",
        details={
            "category": data.category,
            "agency_code": data.agency_code,
        },
    )

    return WhistleblowerAcknowledgement(
        report_id=report.id,
        message="Report received securely. Your submission is encrypted and anonymous.",
    )


@router.get("", response_model=PaginatedResponse[WhistleblowerResponse])
@require_role(["admin", "auditor", "case_officer"])
async def list_whistleblower_reports(
    status: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List whistleblower reports (authorized users only)."""
    query = select(WhistleblowerReport)

    if status:
        query = query.where(WhistleblowerReport.status == status)
    if category:
        query = query.where(WhistleblowerReport.category == category)
    if severity:
        query = query.where(WhistleblowerReport.severity == severity)

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(WhistleblowerReport.submitted_at.desc())

    reports = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[WhistleblowerResponse.model_validate(r) for r in reports],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/stats")
@require_role(["admin", "auditor"])
async def get_whistleblower_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get whistleblower report statistics (no content revealed)."""
    reports = db.execute(select(WhistleblowerReport)).scalars().all()

    by_status = {}
    by_category = {}
    by_severity = {}

    for r in reports:
        status = r.status or "UNKNOWN"
        by_status[status] = by_status.get(status, 0) + 1

        cat = r.category or "UNKNOWN"
        by_category[cat] = by_category.get(cat, 0) + 1

        sev = r.severity or "UNKNOWN"
        by_severity[sev] = by_severity.get(sev, 0) + 1

    return {
        "total_reports": len(reports),
        "by_status": by_status,
        "by_category": by_category,
        "by_severity": by_severity,
    }


@router.get("/{report_id}", response_model=WhistleblowerResponse)
@require_role(["admin", "auditor", "case_officer"])
async def get_whistleblower_report(
    report_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get whistleblower report metadata (content requires separate decryption)."""
    report = db.get(WhistleblowerReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    return WhistleblowerResponse.model_validate(report)


@router.post("/{report_id}/acknowledge")
@require_role(["admin", "case_officer"])
async def acknowledge_report(
    report_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Acknowledge receipt of a whistleblower report."""
    report = db.get(WhistleblowerReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    if report.status != "RECEIVED":
        raise HTTPException(
            status_code=400,
            detail="Report already acknowledged",
        )

    report.status = "UNDER_REVIEW"
    report.acknowledged_at = datetime.utcnow()
    report.case_officer_id = UUID(current_user.id) if current_user.id != "anonymous" else None

    db.commit()

    return {"message": "Report acknowledged", "status": "UNDER_REVIEW"}


@router.patch("/{report_id}/status")
@require_role(["admin", "case_officer"])
async def update_report_status(
    report_id: UUID,
    status: str = Query(..., pattern="^(UNDER_REVIEW|INVESTIGATING|CLOSED)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update whistleblower report status."""
    report = db.get(WhistleblowerReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    old_status = report.status
    report.status = status

    if status == "CLOSED":
        report.resolution_date = datetime.utcnow()

    db.commit()

    return {
        "message": f"Status updated from {old_status} to {status}",
        "report_id": str(report_id),
    }
