"""
Bill management API routes.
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

from app.models import Bill, Vote, BillComment, MemberOfParliament
from app.api.schemas import (
    BillCreate, BillUpdate, BillResponse, BillDetailResponse,
    CommentCreate, CommentResponse, VoteAnalytics, MemberResponse
)

router = APIRouter(prefix="/bills", tags=["Bills"])
event_publisher = EventPublisher()


@router.get("", response_model=PaginatedResponse[BillResponse])
async def list_bills(
    status: Optional[str] = Query(None),
    sector: Optional[str] = Query(None),
    sponsor_id: Optional[UUID] = Query(None),
    search: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List bills with filters."""
    query = select(Bill)

    if status:
        query = query.where(Bill.status == status)
    if sector:
        query = query.where(Bill.sector == sector)
    if sponsor_id:
        query = query.where(Bill.sponsor_id == sponsor_id)
    if search:
        query = query.where(
            or_(
                Bill.title.ilike(f"%{search}%"),
                Bill.bill_number.ilike(f"%{search}%"),
                Bill.summary.ilike(f"%{search}%"),
            )
        )
    if date_from:
        query = query.where(Bill.introduced_date >= date_from)
    if date_to:
        query = query.where(Bill.introduced_date <= date_to)

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(Bill.introduced_date.desc().nullslast())

    bills = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[BillResponse.model_validate(b) for b in bills],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/stats")
@cached(prefix="bills:stats", ttl=600)
async def get_legislative_stats(
    year: Optional[int] = Query(None, ge=2000, le=2100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get legislative statistics."""
    query = select(Bill)
    if year:
        query = query.where(func.extract("year", Bill.introduced_date) == year)

    bills = db.execute(query).scalars().all()

    by_status = {}
    by_sector = {}
    days_to_pass = []

    for bill in bills:
        status = bill.status or "UNKNOWN"
        by_status[status] = by_status.get(status, 0) + 1

        sector = bill.sector or "UNCLASSIFIED"
        by_sector[sector] = by_sector.get(sector, 0) + 1

        if bill.status == "ENACTED" and bill.introduced_date and bill.last_action_date:
            days = (bill.last_action_date - bill.introduced_date).days
            days_to_pass.append(days)

    active_members = db.scalar(
        select(func.count()).where(MemberOfParliament.is_active == True)
    )

    avg_attendance = db.scalar(
        select(func.avg(MemberOfParliament.attendance_rate)).where(
            MemberOfParliament.is_active == True
        )
    ) or 0

    return {
        "total_bills": len(bills),
        "by_status": by_status,
        "by_sector": by_sector,
        "avg_days_to_pass": sum(days_to_pass) / len(days_to_pass) if days_to_pass else 0,
        "active_members": active_members,
        "avg_attendance": float(avg_attendance),
    }


@router.get("/{bill_id}", response_model=BillDetailResponse)
async def get_bill(
    bill_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get bill details with votes and comments."""
    bill = db.get(Bill, bill_id)
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found")

    votes = db.execute(
        select(Vote.vote, func.count().label("count"))
        .where(Vote.bill_id == bill_id)
        .group_by(Vote.vote)
    ).all()

    vote_summary = {row.vote: row.count for row in votes}

    recent_comments = db.execute(
        select(BillComment)
        .where(and_(BillComment.bill_id == bill_id, BillComment.is_approved == True))
        .order_by(BillComment.created_at.desc())
        .limit(10)
    ).scalars().all()

    response = BillDetailResponse.model_validate(bill)

    if bill.sponsor:
        response.sponsor = MemberResponse.model_validate(bill.sponsor)

    response.vote_summary = vote_summary
    response.recent_comments = [CommentResponse.model_validate(c) for c in recent_comments]

    return response


@router.get("/{bill_id}/votes", response_model=VoteAnalytics)
async def get_bill_vote_analytics(
    bill_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get detailed vote analytics for a bill."""
    bill = db.get(Bill, bill_id)
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found")

    votes = db.execute(
        select(Vote, MemberOfParliament)
        .join(MemberOfParliament, Vote.member_id == MemberOfParliament.id)
        .where(Vote.bill_id == bill_id)
    ).all()

    vote_counts = {"YES": 0, "NO": 0, "ABSTAIN": 0, "ABSENT": 0}
    by_party = {}

    for vote, member in votes:
        vote_counts[vote.vote] = vote_counts.get(vote.vote, 0) + 1

        party = member.party or "INDEPENDENT"
        if party not in by_party:
            by_party[party] = {"YES": 0, "NO": 0, "ABSTAIN": 0, "ABSENT": 0}
        by_party[party][vote.vote] += 1

    total_votes = sum(vote_counts.values())
    passed = vote_counts["YES"] > vote_counts["NO"]

    return VoteAnalytics(
        bill_id=bill_id,
        bill_number=bill.bill_number,
        total_votes=total_votes,
        yes_votes=vote_counts["YES"],
        no_votes=vote_counts["NO"],
        abstain_votes=vote_counts["ABSTAIN"],
        absent_members=vote_counts["ABSENT"],
        passed=passed,
        by_party=by_party,
    )


@router.post("", response_model=BillResponse, status_code=201)
async def create_bill(
    data: BillCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new bill."""
    existing = db.execute(
        select(Bill).where(Bill.bill_number == data.bill_number)
    ).scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=400,
            detail=f"Bill {data.bill_number} already exists",
        )

    if data.sponsor_id:
        sponsor = db.get(MemberOfParliament, data.sponsor_id)
        if not sponsor:
            raise HTTPException(status_code=404, detail="Sponsor not found")

    bill_data = data.model_dump()
    bill_data["tags"] = bill_data.get("tags") or []

    bill = Bill(**bill_data, status="PROPOSED")
    db.add(bill)
    db.commit()
    db.refresh(bill)

    event_publisher.publish_budget_event(
        event_type="BILL_INTRODUCED",
        entity_id=str(bill.id),
        payload={
            "bill_number": bill.bill_number,
            "title": bill.title,
            "sponsor_id": str(bill.sponsor_id) if bill.sponsor_id else None,
        },
    )

    invalidate_cache("bills:*")

    return BillResponse.model_validate(bill)


@router.patch("/{bill_id}", response_model=BillResponse)
async def update_bill(
    bill_id: UUID,
    data: BillUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update bill status/details."""
    bill = db.get(Bill, bill_id)
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found")

    update_data = data.model_dump(exclude_unset=True)
    old_status = bill.status

    for field, value in update_data.items():
        setattr(bill, field, value)

    db.commit()
    db.refresh(bill)

    if data.status and data.status != old_status:
        event_publisher.publish_budget_event(
            event_type="BILL_STATUS_CHANGED",
            entity_id=str(bill.id),
            payload={
                "bill_number": bill.bill_number,
                "old_status": old_status,
                "new_status": data.status,
            },
        )

    invalidate_cache("bills:*")

    return BillResponse.model_validate(bill)


@router.post("/{bill_id}/comments", response_model=CommentResponse, status_code=201)
async def add_comment(
    bill_id: UUID,
    data: CommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add a public comment to a bill."""
    bill = db.get(Bill, bill_id)
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found")

    comment = BillComment(
        bill_id=bill_id,
        author_name=data.author_name,
        author_email=data.author_email,
        comment_text=data.comment_text,
        sentiment=data.sentiment,
        is_approved=False,
    )
    db.add(comment)

    bill.public_comments_count += 1

    db.commit()
    db.refresh(comment)

    return CommentResponse.model_validate(comment)


@router.get("/{bill_id}/comments", response_model=PaginatedResponse[CommentResponse])
async def get_bill_comments(
    bill_id: UUID,
    approved_only: bool = Query(True),
    sentiment: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get comments for a bill."""
    bill = db.get(Bill, bill_id)
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found")

    query = select(BillComment).where(BillComment.bill_id == bill_id)

    if approved_only:
        query = query.where(BillComment.is_approved == True)
    if sentiment:
        query = query.where(BillComment.sentiment == sentiment)

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(BillComment.created_at.desc())

    comments = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[CommentResponse.model_validate(c) for c in comments],
        total=total,
        page=page,
        page_size=page_size,
    )
