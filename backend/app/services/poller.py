import asyncio
import logging
from datetime import datetime, timezone, timedelta

from dateutil.parser import parse as parse_dt
from sqlalchemy import select

from ..database import AsyncSessionLocal
from ..models.user import User
from ..models.play_history import PlayHistory
from .spotify import SpotifyClient, decrypt_token, encrypt_token, refresh_access_token

logger = logging.getLogger(__name__)

POLL_INTERVAL_SECONDS = 30 * 60  # 30 minutes


async def _refresh_if_needed(user: User) -> str:
    """Return a valid decrypted access token, refreshing if necessary."""
    expires_at = user.token_expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at - datetime.now(timezone.utc) < timedelta(minutes=5):
        decrypted_refresh = decrypt_token(user.refresh_token)
        data = await refresh_access_token(decrypted_refresh)
        user.access_token = encrypt_token(data["access_token"])
        if "refresh_token" in data:
            user.refresh_token = encrypt_token(data["refresh_token"])
        user.token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=data["expires_in"])
        return data["access_token"]

    return decrypt_token(user.access_token)


async def _poll_user(user: User, db) -> None:
    try:
        access_token = await _refresh_if_needed(user)
        client = SpotifyClient(access_token)
        data = await client.get_recently_played(limit=50)

        for item in data.get("items", []):
            track = item["track"]
            played_at = parse_dt(item["played_at"])
            if played_at.tzinfo is None:
                played_at = played_at.replace(tzinfo=timezone.utc)

            existing = await db.execute(
                select(PlayHistory).where(
                    PlayHistory.user_id == user.id,
                    PlayHistory.track_id == track["id"],
                    PlayHistory.played_at == played_at,
                )
            )
            if existing.scalar_one_or_none() is not None:
                continue

            artists = ", ".join(a["name"] for a in track.get("artists", []))
            album = track.get("album", {})
            images = album.get("images", [])
            art_url = images[0]["url"] if images else None

            db.add(
                PlayHistory(
                    user_id=user.id,
                    track_id=track["id"],
                    track_name=track["name"],
                    artist_name=artists,
                    album_name=album.get("name"),
                    album_art_url=art_url,
                    duration_ms=track["duration_ms"],
                    played_at=played_at,
                )
            )

        await db.commit()
        logger.info("Polled user %s — done", user.spotify_id)
    except Exception:
        logger.exception("Error polling user %s", user.spotify_id)
        await db.rollback()


async def poll_all_users() -> None:
    """Background loop that polls all active users every 30 minutes."""
    while True:
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
        try:
            async with AsyncSessionLocal() as db:
                result = await db.execute(select(User).where(User.is_active == True))
                users = result.scalars().all()
                logger.info("Polling %d active users", len(users))
                for user in users:
                    await _poll_user(user, db)
        except Exception:
            logger.exception("Error in poll loop")


def start_poller() -> asyncio.Task:
    return asyncio.create_task(poll_all_users())
