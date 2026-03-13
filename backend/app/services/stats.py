import uuid
from datetime import datetime, timezone
from typing import Literal

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.play_history import PlayHistory
from ..schemas.track import TrackOut

Period = Literal["alltime", "yearly", "monthly"]


def _period_filter(period: Period):
    now = datetime.now(timezone.utc)
    if period == "yearly":
        start = datetime(now.year, 1, 1, tzinfo=timezone.utc)
        return PlayHistory.played_at >= start
    if period == "monthly":
        start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
        return PlayHistory.played_at >= start
    return None  # alltime


async def top_tracks(
    db: AsyncSession, user_id: uuid.UUID, period: Period, limit: int = 10
) -> list[TrackOut]:
    period_filter = _period_filter(period)

    stmt = (
        select(
            PlayHistory.track_id,
            PlayHistory.track_name,
            PlayHistory.artist_name,
            PlayHistory.album_name,
            PlayHistory.album_art_url,
            func.sum(PlayHistory.duration_ms).label("total_ms"),
            func.count(PlayHistory.id).label("play_count"),
        )
        .where(PlayHistory.user_id == user_id)
        .group_by(
            PlayHistory.track_id,
            PlayHistory.track_name,
            PlayHistory.artist_name,
            PlayHistory.album_name,
            PlayHistory.album_art_url,
        )
        .order_by(func.sum(PlayHistory.duration_ms).desc())
        .limit(limit)
    )

    if period_filter is not None:
        stmt = stmt.where(period_filter)

    result = await db.execute(stmt)
    rows = result.all()

    return [
        TrackOut(
            track_id=row.track_id,
            track_name=row.track_name,
            artist_name=row.artist_name,
            album_name=row.album_name,
            album_art_url=row.album_art_url,
            total_ms=row.total_ms,
            total_minutes=round(row.total_ms / 60000, 2),
            play_count=row.play_count,
        )
        for row in rows
    ]


async def minutes_per_track(
    db: AsyncSession, user_id: uuid.UUID, period: Period
) -> list[TrackOut]:
    return await top_tracks(db, user_id, period, limit=50)


async def total_minutes(
    db: AsyncSession, user_id: uuid.UUID, period: Period
) -> float:
    period_filter = _period_filter(period)

    stmt = select(func.sum(PlayHistory.duration_ms)).where(PlayHistory.user_id == user_id)
    if period_filter is not None:
        stmt = stmt.where(period_filter)

    result = await db.execute(stmt)
    total_ms = result.scalar() or 0
    return round(total_ms / 60000, 2)
