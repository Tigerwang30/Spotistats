import secrets
import string
import uuid
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_db
from ..middleware.auth import create_jwt, get_current_user
from ..models.invite import Invite
from ..models.user import User
from ..schemas.invite import InviteGenerateIn, InviteOut, InviteRedeemIn

router = APIRouter(prefix="/invites", tags=["invites"])


def _generate_code(length: int = 8) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


@router.post("/generate", response_model=InviteOut, status_code=status.HTTP_201_CREATED)
async def generate_invite(
    body: InviteGenerateIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Only the first user (admin) can generate invites — simplest guard
    if not current_user.invite_code_used == "__first__":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    code = _generate_code()
    invite = Invite(
        code=code,
        created_by=current_user.id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=body.expires_in_days),
    )
    db.add(invite)
    await db.commit()
    await db.refresh(invite)
    return invite


@router.post("/redeem")
async def redeem_invite(
    body: InviteRedeemIn,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    pending_user_id = request.cookies.get("pending_user_id")
    if not pending_user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No pending user session")

    result = await db.execute(
        select(Invite).where(Invite.code == body.code.upper().strip())
    )
    invite = result.scalar_one_or_none()
    now = datetime.now(timezone.utc)

    if invite is None:
        raise HTTPException(status_code=404, detail="Invalid invite code")
    if invite.used_by is not None:
        raise HTTPException(status_code=400, detail="Invite already used")

    expires = invite.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < now:
        raise HTTPException(status_code=400, detail="Invite expired")

    user_result = await db.execute(select(User).where(User.id == uuid.UUID(pending_user_id)))
    user = user_result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    user.is_active = True
    user.invite_code_used = invite.code
    invite.used_by = user.id
    await db.commit()

    jwt_token = create_jwt(user.id)
    from fastapi.responses import JSONResponse
    response = JSONResponse({"detail": "Invite redeemed"})
    response.delete_cookie("pending_user_id")
    response.set_cookie(
        "session",
        jwt_token,
        httponly=True,
        max_age=60 * 60 * 24 * settings.JWT_EXPIRE_DAYS,
        samesite="lax",
        secure=False,
    )
    return response
