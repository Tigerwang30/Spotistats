from fastapi import APIRouter, Depends

from ..middleware.auth import get_current_user
from ..models.user import User
from ..schemas.track import NowPlayingOut
from ..services.spotify import SpotifyClient, decrypt_token

router = APIRouter(prefix="/player", tags=["player"])


@router.get("/current", response_model=NowPlayingOut)
async def get_current_track(current_user: User = Depends(get_current_user)):
    access_token = decrypt_token(current_user.access_token)
    client = SpotifyClient(access_token)
    data = await client.get_currently_playing()

    if data is None or not data.get("item"):
        return NowPlayingOut(
            is_playing=False,
            track_id=None,
            track_name=None,
            artist_name=None,
            album_name=None,
            album_art_url=None,
            duration_ms=None,
            progress_ms=None,
        )

    item = data["item"]
    artists = ", ".join(a["name"] for a in item.get("artists", []))
    album = item.get("album", {})
    images = album.get("images", [])

    return NowPlayingOut(
        is_playing=data.get("is_playing", False),
        track_id=item["id"],
        track_name=item["name"],
        artist_name=artists,
        album_name=album.get("name"),
        album_art_url=images[0]["url"] if images else None,
        duration_ms=item["duration_ms"],
        progress_ms=data.get("progress_ms"),
    )
