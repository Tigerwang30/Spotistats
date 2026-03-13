import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..middleware.auth import get_current_user
from ..models.user import User
from ..schemas.stats import StatsOut
from ..schemas.track import TrackOut
from ..services import stats as stats_service

router = APIRouter(prefix="/stats", tags=["stats"])

Period = Literal["alltime", "yearly", "monthly"]


@router.get("/top-tracks", response_model=list[TrackOut])
async def get_top_tracks(
    period: Period = Query(default="alltime"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await stats_service.top_tracks(db, current_user.id, period)


@router.get("/minutes", response_model=list[TrackOut])
async def get_minutes_per_track(
    period: Period = Query(default="alltime"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await stats_service.minutes_per_track(db, current_user.id, period)


@router.get("/total", response_model=StatsOut)
async def get_total_stats(
    period: Period = Query(default="alltime"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    total = await stats_service.total_minutes(db, current_user.id, period)
    tracks = await stats_service.top_tracks(db, current_user.id, period)
    return StatsOut(period=period, total_minutes=total, top_tracks=tracks)
