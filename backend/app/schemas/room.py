from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.schemas.user import UserResponse


class RoomCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    cover_emoji: Optional[str] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Strip whitespace from room name."""
        return v.strip()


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
