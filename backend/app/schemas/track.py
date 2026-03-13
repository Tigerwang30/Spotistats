import uuid
from datetime import datetime
from pydantic import BaseModel


class TrackOut(BaseModel):
    track_id: str
    track_name: str
    artist_name: str
    album_name: str | None
    album_art_url: str | None
    total_ms: int
    total_minutes: float
    play_count: int


class PlayHistoryOut(BaseModel):
    id: uuid.UUID
    track_id: str
    track_name: str
    artist_name: str
    album_name: str | None
    album_art_url: str | None
    duration_ms: int
    played_at: datetime

    model_config = {"from_attributes": True}


class NowPlayingOut(BaseModel):
    is_playing: bool
    track_id: str | None
    track_name: str | None
    artist_name: str | None
    album_name: str | None
    album_art_url: str | None
    duration_ms: int | None
    progress_ms: int | None
