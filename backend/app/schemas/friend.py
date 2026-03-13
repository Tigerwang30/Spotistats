import uuid
from datetime import datetime
from pydantic import BaseModel
from .user import UserPublic
from ..models.friendship import FriendshipStatus


class FriendRequestIn(BaseModel):
    user_id: uuid.UUID


class FriendshipOut(BaseModel):
    id: uuid.UUID
    status: FriendshipStatus
    created_at: datetime
    friend: UserPublic

    model_config = {"from_attributes": True}


class FriendRequestOut(BaseModel):
    id: uuid.UUID
    status: FriendshipStatus
    created_at: datetime
    requester: UserPublic

    model_config = {"from_attributes": True}
