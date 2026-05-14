from datetime import datetime
from typing import Optional, TypedDict

from bson import ObjectId


class RoomMovieDocument(TypedDict):
    _id: ObjectId
    room_id: str
    tmdb_id: int
    title: str
    poster_url: Optional[str]
    year: Optional[int]
    genres: list[str]
    runtime: Optional[int]
    overview: str
    vote_average: float
    added_by: str
    added_at: datetime
    status: str
    intent_tags: list[str]
    note: Optional[str]
    watched_at: Optional[datetime]
