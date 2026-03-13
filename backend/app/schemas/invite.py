import uuid
from datetime import datetime
from pydantic import BaseModel


class InviteGenerateIn(BaseModel):
    expires_in_days: int = 30


class InviteRedeemIn(BaseModel):
    code: str


class InviteOut(BaseModel):
    id: uuid.UUID
    code: str
    expires_at: datetime
    created_at: datetime
    used_by: uuid.UUID | None

    model_config = {"from_attributes": True}
