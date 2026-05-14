from datetime import datetime
from typing import Optional, TypedDict

from bson import ObjectId


class RoomDocument(TypedDict):
    _id: ObjectId
    name: str
    created_by: str
    members: list[str]
    invite_code: str
    created_at: datetime
    cover_emoji: Optional[str]
