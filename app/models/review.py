"""Review model for CineCircle."""

from datetime import datetime
from typing import Optional

from bson import ObjectId
from pydantic import BaseModel, Field


class Review(BaseModel):
    """Review model for storing movie reviews in MongoDB."""

    id: Optional[ObjectId] = Field(None, alias="_id")
    room_movie_id: str  # reference to room_movies doc
    room_id: str
    tmdb_id: int
    user_id: str
    rating: float  # 0.5 to 5.0, increments of 0.5
    review_text: Optional[str] = None
    favorite_scene: Optional[str] = None
    mood_tags: list[str] = Field(default_factory=list)
    contains_spoiler: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        """Pydantic config."""

        populate_by_name = True
        arbitrary_types_allowed = True
