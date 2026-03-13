from pydantic import BaseModel
from .track import TrackOut


class StatsOut(BaseModel):
    period: str
    total_minutes: float
    top_tracks: list[TrackOut]
