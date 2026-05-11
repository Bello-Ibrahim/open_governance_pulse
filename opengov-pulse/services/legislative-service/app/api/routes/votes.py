"""
Vote recording and analytics API routes.
"""

from datetime import datetime
from typing import Optional, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User
from ogp_common.cache import cached, invalidate_cache
from ogp_common.events import EventPublisher
from ogp_common.schemas import PaginatedResponse

from app.models import Vote, Bill, MemberOfParliament
from app.api.schemas import VoteCreate, VoteResponse, VoteWithMember, VoteWithBill

router = APIRouter(prefix="/votes", tags=["Votes"])
event_publisher = EventPublisher()


@router.get("", response_model=PaginatedResponse[VoteWithMember])
async def list_votes(
    bill_id: Optional[UUID] = Query(None),
    member_id: Optional[UUID] = Query(None),
    vote_type: Optional[str] = Query(None, pattern="^(YES|NO|ABSTAIN|ABSENT)$"),
    party: Optional[str] = Query(None),
    session_id: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List votes with filters."""
    query = select(Vote, MemberOfParliament).join(
        MemberOfParliament, Vote.member_id == MemberOfParliament.id
    )

    if bill_id:
        query = query.where(Vote.bill_id == bill_id)
    if member_id:
        query = query.where(Vote.member_id == member_id)
    if vote_type:
        query = query.where(Vote.vote == vote_type)
    if party:
        query = query.where(MemberOfParliament.party == party)
    if session_id:
        query = query.where(Vote.session_id == session_id)

    count_query = (
        select(func.count())
        .select_from(Vote)
        .join(MemberOfParliament, Vote.member_id == MemberOfParliament.id)
    )
    if bill_id:
        count_query = count_query.where(Vote.bill_id == bill_id)
    if member_id:
        count_query = count_query.where(Vote.member_id == member_id)
    if vote_type:
        count_query = count_query.where(Vote.vote == vote_type)
    if party:
        count_query = count_query.where(MemberOfParliament.party == party)
    if session_id:
        count_query = count_query.where(Vote.session_id == session_id)

    total = db.scalar(count_query)

    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.order_by(Vote.vote_date.desc().nullslast())

    results = db.execute(query).all()

    items = []
    for vote, member in results:
        response = VoteWithMember.model_validate(vote)
        response.member_name = member.name
        response.member_party = member.party
        items.append(response)

    return PaginatedResponse.create(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/analytics")
@cached(prefix="votes:analytics", ttl=600)
async def get_vote_analytics(
    bill_id: Optional[UUID] = Query(None),
    session_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get vote analytics by party and outcome."""
    query = select(Vote, MemberOfParliament).join(
        MemberOfParliament, Vote.member_id == MemberOfParliament.id
    )

    if bill_id:
        query = query.where(Vote.bill_id == bill_id)
    if session_id:
        query = query.where(Vote.session_id == session_id)

    results = db.execute(query).all()

    by_party = {}
    by_vote = {"YES": 0, "NO": 0, "ABSTAIN": 0, "ABSENT": 0}

    for vote, member in results:
        by_vote[vote.vote] = by_vote.get(vote.vote, 0) + 1

        party = member.party or "INDEPENDENT"
        if party not in by_party:
            by_party[party] = {"YES": 0, "NO": 0, "ABSTAIN": 0, "ABSENT": 0}
        by_party[party][vote.vote] += 1

    total_votes = sum(by_vote.values())

    return {
        "total_votes": total_votes,
        "by_vote": by_vote,
        "by_party": by_party,
        "participation_rate": (total_votes - by_vote["ABSENT"]) / total_votes * 100 if total_votes > 0 else 0,
    }


@router.get("/party-alignment")
@cached(prefix="votes:party_alignment", ttl=600)
async def get_party_alignment(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get party alignment statistics on bills."""
    votes = db.execute(
        select(Vote, MemberOfParliament, Bill)
        .join(MemberOfParliament, Vote.member_id == MemberOfParliament.id)
        .join(Bill, Vote.bill_id == Bill.id)
    ).all()

    bill_party_votes = {}
    for vote, member, bill in votes:
        key = (str(bill.id), member.party or "INDEPENDENT")
        if key not in bill_party_votes:
            bill_party_votes[key] = {"YES": 0, "NO": 0, "ABSTAIN": 0, "ABSENT": 0}
        bill_party_votes[key][vote.vote] += 1

    party_stats = {}
    for (bill_id, party), vote_counts in bill_party_votes.items():
        if party not in party_stats:
            party_stats[party] = {"bills": 0, "unified_votes": 0}

        party_stats[party]["bills"] += 1
        total = sum(vote_counts.values())
        max_vote = max(vote_counts.values())

        if total > 0 and max_vote / total >= 0.8:
            party_stats[party]["unified_votes"] += 1

    return {
        party: {
            "total_bills_voted": stats["bills"],
            "unified_position": stats["unified_votes"],
            "unity_rate": stats["unified_votes"] / stats["bills"] * 100 if stats["bills"] > 0 else 0,
        }
        for party, stats in party_stats.items()
    }


@router.post("", response_model=VoteResponse, status_code=201)
async def record_vote(
    data: VoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record a vote on a bill."""
    bill = db.get(Bill, data.bill_id)
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found")

    member = db.get(MemberOfParliament, data.member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    existing = db.execute(
        select(Vote).where(
            and_(Vote.bill_id == data.bill_id, Vote.member_id == data.member_id)
        )
    ).scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Vote already recorded for this member on this bill",
        )

    vote = Vote(**data.model_dump())
    db.add(vote)
    db.commit()
    db.refresh(vote)

    event_publisher.publish_budget_event(
        event_type="VOTE_RECORDED",
        entity_id=str(vote.id),
        payload={
            "bill_id": str(data.bill_id),
            "bill_number": bill.bill_number,
            "member_id": str(data.member_id),
            "member_name": member.name,
            "vote": data.vote,
        },
    )

    invalidate_cache("votes:*")

    return VoteResponse.model_validate(vote)


@router.post("/bulk", status_code=201)
async def record_bulk_votes(
    votes: List[VoteCreate],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record multiple votes at once (e.g., for a voting session)."""
    created = []
    errors = []

    for vote_data in votes:
        try:
            bill = db.get(Bill, vote_data.bill_id)
            member = db.get(MemberOfParliament, vote_data.member_id)

            if not bill:
                errors.append({"vote": vote_data.model_dump(), "error": "Bill not found"})
                continue
            if not member:
                errors.append({"vote": vote_data.model_dump(), "error": "Member not found"})
                continue

            existing = db.execute(
                select(Vote).where(
                    and_(Vote.bill_id == vote_data.bill_id, Vote.member_id == vote_data.member_id)
                )
            ).scalar_one_or_none()

            if existing:
                errors.append({"vote": vote_data.model_dump(), "error": "Duplicate vote"})
                continue

            vote = Vote(**vote_data.model_dump())
            db.add(vote)
            created.append(vote_data.model_dump())
        except Exception as e:
            errors.append({"vote": vote_data.model_dump(), "error": str(e)})

    db.commit()

    invalidate_cache("votes:*")

    return {
        "created": len(created),
        "errors": len(errors),
        "error_details": errors if errors else None,
    }
