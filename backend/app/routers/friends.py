import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..database import get_db
from ..middleware.auth import get_current_user
from ..models.friendship import Friendship, FriendshipStatus
from ..models.user import User
from ..schemas.friend import FriendRequestIn, FriendRequestOut, FriendshipOut
from ..schemas.track import TrackOut
from ..services import stats as stats_service

router = APIRouter(prefix="/friends", tags=["friends"])

Period = Literal["alltime", "yearly", "monthly"]


@router.get("", response_model=list[FriendshipOut])
async def list_friends(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Friendship)
        .options(selectinload(Friendship.requester), selectinload(Friendship.receiver))
        .where(
            Friendship.status == FriendshipStatus.accepted,
            or_(Friendship.requester_id == current_user.id, Friendship.receiver_id == current_user.id),
        )
    )
    friendships = result.scalars().all()

    out = []
    for f in friendships:
        friend = f.receiver if f.requester_id == current_user.id else f.requester
        out.append(FriendshipOut(id=f.id, status=f.status, created_at=f.created_at, friend=friend))
    return out


@router.post("/request", status_code=status.HTTP_201_CREATED)
async def send_friend_request(
    body: FriendRequestIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if body.user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot friend yourself")

    target_result = await db.execute(select(User).where(User.id == body.user_id, User.is_active == True))
    target = target_result.scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")

    existing = await db.execute(
        select(Friendship).where(
            or_(
                (Friendship.requester_id == current_user.id) & (Friendship.receiver_id == body.user_id),
                (Friendship.requester_id == body.user_id) & (Friendship.receiver_id == current_user.id),
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Friendship already exists")

    friendship = Friendship(requester_id=current_user.id, receiver_id=body.user_id)
    db.add(friendship)
    await db.commit()
    return {"detail": "Request sent"}


@router.get("/requests", response_model=list[FriendRequestOut])
async def get_friend_requests(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Friendship)
        .options(selectinload(Friendship.requester))
        .where(
            Friendship.receiver_id == current_user.id,
            Friendship.status == FriendshipStatus.pending,
        )
    )
    friendships = result.scalars().all()
    return [FriendRequestOut(id=f.id, status=f.status, created_at=f.created_at, requester=f.requester) for f in friendships]


@router.post("/{friendship_id}/accept")
async def accept_request(
    friendship_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Friendship).where(
            Friendship.id == friendship_id,
            Friendship.receiver_id == current_user.id,
            Friendship.status == FriendshipStatus.pending,
        )
    )
    friendship = result.scalar_one_or_none()
    if friendship is None:
        raise HTTPException(status_code=404, detail="Request not found")
    friendship.status = FriendshipStatus.accepted
    await db.commit()
    return {"detail": "Accepted"}


@router.post("/{friendship_id}/reject")
async def reject_request(
    friendship_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Friendship).where(
            Friendship.id == friendship_id,
            Friendship.receiver_id == current_user.id,
            Friendship.status == FriendshipStatus.pending,
        )
    )
    friendship = result.scalar_one_or_none()
    if friendship is None:
        raise HTTPException(status_code=404, detail="Request not found")
    await db.delete(friendship)
    await db.commit()
    return {"detail": "Rejected"}


@router.get("/{friend_id}/stats", response_model=list[TrackOut])
async def get_friend_stats(
    friend_id: uuid.UUID,
    period: Period = Query(default="alltime"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Verify accepted friendship
    friendship = await db.execute(
        select(Friendship).where(
            Friendship.status == FriendshipStatus.accepted,
            or_(
                (Friendship.requester_id == current_user.id) & (Friendship.receiver_id == friend_id),
                (Friendship.requester_id == friend_id) & (Friendship.receiver_id == current_user.id),
            ),
        )
    )
    if friendship.scalar_one_or_none() is None:
        raise HTTPException(status_code=403, detail="Not friends with this user")

    return await stats_service.top_tracks(db, friend_id, period)
