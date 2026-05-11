"""
Procurement/tender management API routes.
"""

from datetime import datetime, date
from typing import Optional, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User
from ogp_common.cache import cached, invalidate_cache
from ogp_common.events import EventPublisher
from ogp_common.schemas import PaginatedResponse

from app.models import Procurement, Vendor
from app.api.schemas import (
    ProcurementCreate, ProcurementUpdate, ProcurementResponse,
    ProcurementDetailResponse, ProcurementStats, VendorResponse, VendorCreate, VendorUpdate, VendorDetailResponse
)

router = APIRouter(prefix="/procurement", tags=["Procurement"])
event_publisher = EventPublisher()


@router.get("", response_model=PaginatedResponse[ProcurementResponse])
async def list_procurements(
    ministry_code: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    procurement_method: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    min_value: Optional[float] = Query(None, ge=0),
    max_value: Optional[float] = Query(None, ge=0),
    has_anomaly: Optional[bool] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List procurement/tenders with filters."""
    query = select(Procurement)

    if ministry_code:
        query = query.where(Procurement.ministry_code == ministry_code)
    if status:
        query = query.where(Procurement.status == status)
    if procurement_method:
        query = query.where(Procurement.procurement_method == procurement_method)
    if date_from:
        query = query.where(
            or_(
                Procurement.publication_date >= date_from,
                Procurement.award_date >= date_from,
            )
        )
    if date_to:
        query = query.where(
            or_(
                Procurement.publication_date <= date_to,
                Procurement.award_date <= date_to,
            )
        )
    if min_value is not None:
        query = query.where(
            or_(
                Procurement.estimated_value >= min_value,
                Procurement.contract_value >= min_value,
            )
        )
    if max_value is not None:
        query = query.where(
            or_(
                Procurement.estimated_value <= max_value,
                Procurement.contract_value <= max_value,
            )
        )
    if has_anomaly is not None:
        if has_anomaly:
            query = query.where(func.jsonb_array_length(Procurement.anomaly_flags) > 0)
        else:
            query = query.where(func.jsonb_array_length(Procurement.anomaly_flags) == 0)

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(Procurement.created_at.desc())

    procurements = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[ProcurementResponse.model_validate(p) for p in procurements],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/stats", response_model=ProcurementStats)
@cached(prefix="procurement:stats", ttl=600)
async def get_procurement_stats(
    fiscal_year: Optional[int] = Query(None, ge=2000, le=2100),
    ministry_code: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get procurement statistics."""
    query = select(Procurement)

    if fiscal_year:
        start_date = date(fiscal_year, 1, 1)
        end_date = date(fiscal_year, 12, 31)
        query = query.where(
            and_(
                Procurement.publication_date >= start_date,
                Procurement.publication_date <= end_date,
            )
        )
    if ministry_code:
        query = query.where(Procurement.ministry_code == ministry_code)

    procurements = db.execute(query).scalars().all()

    total_value = sum(
        p.contract_value or p.estimated_value or 0 for p in procurements
    )

    by_status = {}
    by_method = {}
    total_bidders = 0
    with_bidders = 0
    single_bidder = 0

    for p in procurements:
        status = p.status or "UNKNOWN"
        by_status[status] = by_status.get(status, 0) + 1

        method = p.procurement_method or "UNKNOWN"
        by_method[method] = by_method.get(method, 0) + 1

        if p.bidders_count is not None:
            total_bidders += p.bidders_count
            with_bidders += 1
            if p.bidders_count == 1:
                single_bidder += 1

    return ProcurementStats(
        total_tenders=len(procurements),
        total_value=total_value,
        by_status=by_status,
        by_method=by_method,
        avg_bidders=total_bidders / with_bidders if with_bidders > 0 else 0,
        single_bidder_percentage=single_bidder / with_bidders * 100 if with_bidders > 0 else 0,
    )


@router.get("/{procurement_id}", response_model=ProcurementDetailResponse)
async def get_procurement(
    procurement_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get procurement details."""
    procurement = db.get(Procurement, procurement_id)
    if not procurement:
        raise HTTPException(status_code=404, detail="Procurement not found")

    response = ProcurementDetailResponse.model_validate(procurement)

    if procurement.winner_vendor:
        response.winner_vendor = VendorResponse.model_validate(procurement.winner_vendor)

    if procurement.estimated_value and procurement.contract_value:
        variance = (procurement.contract_value - procurement.estimated_value) / procurement.estimated_value * 100
        response.value_variance = float(variance)

    return response


@router.post("", response_model=ProcurementResponse, status_code=201)
async def create_procurement(
    data: ProcurementCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new procurement/tender."""
    existing = db.execute(
        select(Procurement).where(Procurement.tender_number == data.tender_number)
    ).scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=400,
            detail=f"Tender {data.tender_number} already exists",
        )

    procurement = Procurement(**data.model_dump(), status="OPEN")
    db.add(procurement)
    db.commit()
    db.refresh(procurement)

    event_publisher.publish_procurement_event(
        event_type="PROCUREMENT_CREATED",
        entity_id=str(procurement.id),
        payload={
            "tender_number": procurement.tender_number,
            "title": procurement.title,
            "estimated_value": float(procurement.estimated_value) if procurement.estimated_value else None,
        },
    )

    invalidate_cache("procurement:*")

    return ProcurementResponse.model_validate(procurement)


@router.patch("/{procurement_id}", response_model=ProcurementResponse)
async def update_procurement(
    procurement_id: UUID,
    data: ProcurementUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update procurement status/details."""
    procurement = db.get(Procurement, procurement_id)
    if not procurement:
        raise HTTPException(status_code=404, detail="Procurement not found")

    update_data = data.model_dump(exclude_unset=True)
    old_status = procurement.status

    for field, value in update_data.items():
        setattr(procurement, field, value)

    if data.winner_vendor_id:
        vendor = db.get(Vendor, data.winner_vendor_id)
        if vendor:
            vendor.total_contracts += 1
            vendor.total_value = (vendor.total_value or 0) + (procurement.contract_value or 0)

    db.commit()
    db.refresh(procurement)

    event_type = "PROCUREMENT_UPDATED"
    if data.status == "AWARDED" and old_status != "AWARDED":
        event_type = "PROCUREMENT_AWARDED"

    event_publisher.publish_procurement_event(
        event_type=event_type,
        entity_id=str(procurement.id),
        payload={
            "tender_number": procurement.tender_number,
            "status": procurement.status,
            "contract_value": float(procurement.contract_value) if procurement.contract_value else None,
            "winner_vendor_id": str(procurement.winner_vendor_id) if procurement.winner_vendor_id else None,
        },
    )

    invalidate_cache("procurement:*")

    return ProcurementResponse.model_validate(procurement)


@router.get("/vendors/", response_model=PaginatedResponse[VendorResponse])
async def list_vendors(
    search: Optional[str] = Query(None),
    has_flags: Optional[bool] = Query(None),
    min_contracts: Optional[int] = Query(None, ge=0),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List vendors with filters."""
    query = select(Vendor)

    if search:
        query = query.where(
            or_(
                Vendor.name.ilike(f"%{search}%"),
                Vendor.registration_number.ilike(f"%{search}%"),
            )
        )
    if has_flags is not None:
        if has_flags:
            query = query.where(func.jsonb_array_length(Vendor.flags) > 0)
        else:
            query = query.where(func.jsonb_array_length(Vendor.flags) == 0)
    if min_contracts is not None:
        query = query.where(Vendor.total_contracts >= min_contracts)

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(Vendor.total_value.desc())

    vendors = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[VendorResponse.model_validate(v) for v in vendors],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/vendors/{vendor_id}", response_model=VendorDetailResponse)
async def get_vendor(
    vendor_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get vendor details with contract history."""
    vendor = db.get(Vendor, vendor_id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    recent_contracts = db.execute(
        select(Procurement)
        .where(Procurement.winner_vendor_id == vendor_id)
        .order_by(Procurement.award_date.desc())
        .limit(10)
    ).scalars().all()

    response = VendorDetailResponse.model_validate(vendor)
    response.recent_contracts = [
        {
            "id": str(c.id),
            "tender_number": c.tender_number,
            "title": c.title,
            "contract_value": float(c.contract_value) if c.contract_value else None,
            "status": c.status,
        }
        for c in recent_contracts
    ]

    return response


@router.post("/vendors/", response_model=VendorResponse, status_code=201)
async def create_vendor(
    data: VendorCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Register a new vendor."""
    if data.registration_number:
        existing = db.execute(
            select(Vendor).where(Vendor.registration_number == data.registration_number)
        ).scalar_one_or_none()

        if existing:
            raise HTTPException(
                status_code=400,
                detail=f"Vendor with registration {data.registration_number} already exists",
            )

    vendor = Vendor(**data.model_dump())
    db.add(vendor)
    db.commit()
    db.refresh(vendor)

    return VendorResponse.model_validate(vendor)


@router.patch("/vendors/{vendor_id}", response_model=VendorResponse)
async def update_vendor(
    vendor_id: UUID,
    data: VendorUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update vendor information."""
    vendor = db.get(Vendor, vendor_id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(vendor, field, value)

    db.commit()
    db.refresh(vendor)

    return VendorResponse.model_validate(vendor)
