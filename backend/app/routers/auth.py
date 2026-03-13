import secrets
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_db
from ..middleware.auth import create_jwt
from ..models.user import User
from ..services.spotify import (
    build_auth_url,
    decrypt_token,
    encrypt_token,
    exchange_code,
    generate_pkce_pair,
    SpotifyClient,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/login")
async def login(response: Response):
    verifier, challenge = generate_pkce_pair()
    state = secrets.token_urlsafe(16)
    auth_url = build_auth_url(challenge, state)

    redirect = RedirectResponse(url=auth_url)
    # Store verifier + state in cookies (httpOnly, short-lived)
    redirect.set_cookie("pkce_verifier", verifier, httponly=True, max_age=600, samesite="lax")
    redirect.set_cookie("oauth_state", state, httponly=True, max_age=600, samesite="lax")
    return redirect


@router.get("/callback")
async def callback(
    request: Request,
    code: str,
    state: str,
    db: AsyncSession = Depends(get_db),
):
    stored_state = request.cookies.get("oauth_state")
    if stored_state != state:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="State mismatch")

    verifier = request.cookies.get("pkce_verifier")
    if not verifier:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing PKCE verifier")

    token_data = await exchange_code(code, verifier)
    access_token = token_data["access_token"]
    refresh_token = token_data["refresh_token"]
    expires_in = token_data["expires_in"]

    spotify_client = SpotifyClient(access_token)
    profile = await spotify_client.get_user_profile()

    # Check if this is the first-ever user
    count_result = await db.execute(select(func.count()).select_from(User))
    user_count = count_result.scalar()
    is_first_user = user_count == 0

    # Upsert user
    result = await db.execute(select(User).where(User.spotify_id == profile["id"]))
    user = result.scalar_one_or_none()

    token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

    if user is None:
        user = User(
            spotify_id=profile["id"],
            display_name=profile.get("display_name"),
            avatar_url=(profile.get("images") or [{}])[0].get("url"),
            access_token=encrypt_token(access_token),
            refresh_token=encrypt_token(refresh_token),
            token_expires_at=token_expires_at,
            is_active=is_first_user,
            invite_code_used="__first__" if is_first_user else None,
        )
        db.add(user)
    else:
        user.display_name = profile.get("display_name")
        avatar_images = profile.get("images") or []
        user.avatar_url = avatar_images[0].get("url") if avatar_images else None
        user.access_token = encrypt_token(access_token)
        user.refresh_token = encrypt_token(refresh_token)
        user.token_expires_at = token_expires_at

    await db.commit()
    await db.refresh(user)

    # New user who is not first — send to invite redemption
    if not user.is_active:
        redirect = RedirectResponse(url=f"{settings.FRONTEND_URL}/invite")
        redirect.delete_cookie("pkce_verifier")
        redirect.delete_cookie("oauth_state")
        # Store user id in a temp cookie so invite redemption knows who to activate
        redirect.set_cookie("pending_user_id", str(user.id), httponly=True, max_age=3600, samesite="lax")
        return redirect

    jwt_token = create_jwt(user.id)
    redirect = RedirectResponse(url=f"{settings.FRONTEND_URL}/dashboard")
    redirect.delete_cookie("pkce_verifier")
    redirect.delete_cookie("oauth_state")
    redirect.set_cookie(
        "session",
        jwt_token,
        httponly=True,
        max_age=60 * 60 * 24 * settings.JWT_EXPIRE_DAYS,
        samesite="lax",
        secure=False,  # set True in production
    )
    return redirect


@router.get("/logout")
async def logout():
    redirect = RedirectResponse(url=settings.FRONTEND_URL)
    redirect.delete_cookie("session")
    return redirect
