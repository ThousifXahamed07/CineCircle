from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.user import UserResponse


class RoomCreate(BaseModel):
    name: str = Field(..., min_length=1)
    cover_emoji: Optional[str] = None


class RoomResponse(BaseModel):
    id: str
    name: str
    members: list[UserResponse]
    invite_code: str
    created_by: str
    created_at: datetime
    cover_emoji: Optional[str] = None
    movie_count: int
    watched_count: int


class RoomInviteJoin(BaseModel):
    invite_code: str


class RoomInviteResponse(BaseModel):
    invite_code: str
    room_name: str
    member_count: int
