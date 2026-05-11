"""
Member of Parliament API routes.
"""

from datetime import datetime
from typing import Optional, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User
from ogp_common.cache import cached, invalidate_cache
from ogp_common.schemas import PaginatedResponse

from app.models import MemberOfParliament, Bill, Vote
from app.api.schemas import (
    MemberCreate, MemberUpdate, MemberResponse, MemberDetailResponse,
    MemberVotingRecord, VoteWithBill, BillSummaryResponse
)

router = APIRouter(prefix="/members", tags=["Members"])


@router.get("", response_model=PaginatedResponse[MemberResponse])
async def list_members(
    party: Optional[str] = Query(None),
    chamber: Optional[str] = Query(None, pattern="^(HOUSE|SENATE)$"),
    constituency: Optional[str] = Query(None),
    is_active: Optional[bool] = Query(None),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List members of parliament with filters."""
    query = select(MemberOfParliament)

    if party:
        query = query.where(MemberOfParliament.party == party)
    if chamber:
        query = query.where(MemberOfParliament.chamber == chamber)
    if constituency:
        query = query.where(MemberOfParliament.constituency.ilike(f"%{constituency}%"))
    if is_active is not None:
        query = query.where(MemberOfParliament.is_active == is_active)
    if search:
        query = query.where(
            or_(
                MemberOfParliament.name.ilike(f"%{search}%"),
                MemberOfParliament.constituency.ilike(f"%{search}%"),
            )
        )

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(MemberOfParliament.name)

    members = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[MemberResponse.model_validate(m) for m in members],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/parties")
@cached(prefix="members:parties", ttl=3600)
async def get_parties(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get list of political parties with member counts."""
    results = db.execute(
        select(
            MemberOfParliament.party,
            func.count().label("count"),
            func.count().filter(MemberOfParliament.is_active == True).label("active"),
        )
        .group_by(MemberOfParliament.party)
        .order_by(func.count().desc())
    ).all()

    return [
        {
            "party": row.party or "INDEPENDENT",
            "total_members": row.count,
            "active_members": row.active,
        }
        for row in results
    ]


@router.get("/attendance-ranking")
@cached(prefix="members:attendance", ttl=600)
async def get_attendance_ranking(
    chamber: Optional[str] = Query(None, pattern="^(HOUSE|SENATE)$"),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get members ranked by attendance rate."""
    query = (
        select(MemberOfParliament)
        .where(
            and_(
                MemberOfParliament.is_active == True,
                MemberOfParliament.attendance_rate.isnot(None),
            )
        )
    )

    if chamber:
        query = query.where(MemberOfParliament.chamber == chamber)

    query = query.order_by(MemberOfParliament.attendance_rate.desc()).limit(limit)

    members = db.execute(query).scalars().all()

    return [
        {
            "id": str(m.id),
            "name": m.name,
            "party": m.party,
            "constituency": m.constituency,
            "attendance_rate": float(m.attendance_rate),
        }
        for m in members
    ]


@router.get("/{member_id}", response_model=MemberDetailResponse)
async def get_member(
    member_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get member details with voting record."""
    member = db.get(MemberOfParliament, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    sponsored_count = db.scalar(
        select(func.count()).where(Bill.sponsor_id == member_id)
    )

    votes = db.execute(
        select(Vote.vote, func.count().label("count"))
        .where(Vote.member_id == member_id)
        .group_by(Vote.vote)
    ).all()

    voting_record = {row.vote: row.count for row in votes}
    total_votes = sum(voting_record.values())

    recent_votes = db.execute(
        select(Vote, Bill)
        .join(Bill, Vote.bill_id == Bill.id)
        .where(Vote.member_id == member_id)
        .order_by(Vote.vote_date.desc().nullslast())
        .limit(10)
    ).all()

    recent_activity = [
        {
            "type": "vote",
            "bill_number": bill.bill_number,
            "bill_title": bill.title,
            "vote": vote.vote,
            "date": vote.vote_date.isoformat() if vote.vote_date else None,
        }
        for vote, bill in recent_votes
    ]

    response = MemberDetailResponse.model_validate(member)
    response.sponsored_bills_count = sponsored_count
    response.votes_cast_count = total_votes
    response.voting_record = voting_record
    response.recent_activity = recent_activity

    return response


@router.get("/{member_id}/voting-record", response_model=MemberVotingRecord)
async def get_member_voting_record(
    member_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get detailed voting statistics for a member."""
    member = db.get(MemberOfParliament, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    votes = db.execute(
        select(Vote.vote, func.count().label("count"))
        .where(Vote.member_id == member_id)
        .group_by(Vote.vote)
    ).all()

    vote_counts = {"YES": 0, "NO": 0, "ABSTAIN": 0, "ABSENT": 0}
    for row in votes:
        vote_counts[row.vote] = row.count

    total = sum(vote_counts.values())
    if total == 0:
        return MemberVotingRecord(
            member_id=member_id,
            total_votes=0,
            yes_percentage=0,
            no_percentage=0,
            abstain_percentage=0,
            absent_percentage=0,
            party_alignment=0,
        )

    party_votes = db.execute(
        select(Vote, MemberOfParliament)
        .join(MemberOfParliament, Vote.member_id == MemberOfParliament.id)
        .where(
            and_(
                MemberOfParliament.party == member.party,
                Vote.bill_id.in_(
                    select(Vote.bill_id).where(Vote.member_id == member_id)
                ),
            )
        )
    ).all()

    member_votes_by_bill = {}
    party_majority_by_bill = {}

    for vote, mp in party_votes:
        bill_id = str(vote.bill_id)
        if mp.id == member_id:
            member_votes_by_bill[bill_id] = vote.vote
        else:
            if bill_id not in party_majority_by_bill:
                party_majority_by_bill[bill_id] = {}
            party_majority_by_bill[bill_id][vote.vote] = party_majority_by_bill[bill_id].get(vote.vote, 0) + 1

    aligned = 0
    for bill_id, member_vote in member_votes_by_bill.items():
        if bill_id in party_majority_by_bill:
            party_votes_for_bill = party_majority_by_bill[bill_id]
            majority_vote = max(party_votes_for_bill, key=party_votes_for_bill.get)
            if member_vote == majority_vote:
                aligned += 1

    party_alignment = aligned / len(member_votes_by_bill) * 100 if member_votes_by_bill else 0

    return MemberVotingRecord(
        member_id=member_id,
        total_votes=total,
        yes_percentage=vote_counts["YES"] / total * 100,
        no_percentage=vote_counts["NO"] / total * 100,
        abstain_percentage=vote_counts["ABSTAIN"] / total * 100,
        absent_percentage=vote_counts["ABSENT"] / total * 100,
        party_alignment=party_alignment,
    )


@router.get("/{member_id}/sponsored-bills", response_model=PaginatedResponse[BillSummaryResponse])
async def get_sponsored_bills(
    member_id: UUID,
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get bills sponsored by a member."""
    member = db.get(MemberOfParliament, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    query = select(Bill).where(Bill.sponsor_id == member_id)

    if status:
        query = query.where(Bill.status == status)

    total = db.scalar(select(func.count()).select_from(query.subquery()))

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(Bill.introduced_date.desc().nullslast())

    bills = db.execute(query).scalars().all()

    return PaginatedResponse.create(
        items=[BillSummaryResponse.model_validate(b) for b in bills],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=MemberResponse, status_code=201)
async def create_member(
    data: MemberCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Register a new member of parliament."""
    member = MemberOfParliament(**data.model_dump())
    db.add(member)
    db.commit()
    db.refresh(member)

    invalidate_cache("members:*")

    return MemberResponse.model_validate(member)


@router.patch("/{member_id}", response_model=MemberResponse)
async def update_member(
    member_id: UUID,
    data: MemberUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update member information."""
    member = db.get(MemberOfParliament, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(member, field, value)

    db.commit()
    db.refresh(member)

    invalidate_cache("members:*")

    return MemberResponse.model_validate(member)
