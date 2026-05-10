from datetime import datetime
from typing import Optional, TypedDict

from bson import ObjectId


class UserDocument(TypedDict):
    _id: ObjectId
    email: str
    username: str
    hashed_password: Optional[str]
    avatar_url: Optional[str]
    google_id: Optional[str]
    created_at: datetime
    rooms: list[str]
