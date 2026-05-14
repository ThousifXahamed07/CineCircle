from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.schemas.user import UserResponse


MovieStatus = Literal["planned", "watching", "watched"]

INTENT_TAG_OPTIONS = {
    "mind_bending",
    "comfort_movie",
    "heartbreak",
    "funny_af",
    "cinematography",
    "dark",
    "late_night_vibe",
    "life_changing",
    "feel_good",
    "action_packed",
    "slow_burn",
    "cult_classic",
}


class MovieSearchResult(BaseModel):
    tmdb_id: int
    title: str
    year: Optional[int] = None
    poster_url: Optional[str] = None
    overview: str = ""
    genres: list[str] = Field(default_factory=list)
    vote_average: float = 0
    runtime: Optional[int] = None
    original_language: Optional[str] = None


class MovieDetail(MovieSearchResult):
    pass


class AddMovieRequest(BaseModel):
    tmdb_id: int
    intent_tags: list[str] = Field(default_factory=list)
    note: Optional[str] = None

    @field_validator("intent_tags")
    @classmethod
    def validate_intent_tags(cls, intent_tags: list[str]) -> list[str]:
        invalid_tags = sorted(set(intent_tags) - INTENT_TAG_OPTIONS)
        if invalid_tags:
            raise ValueError(f"Invalid intent tags: {', '.join(invalid_tags)}")
        return intent_tags


class MovieResponse(BaseModel):
    id: str
    room_id: str
    tmdb_id: int
    title: str
    poster_url: Optional[str] = None
    year: Optional[int] = None
    genres: list[str]
    runtime: Optional[int] = None
    overview: str
    vote_average: float
    added_by: str
    added_by_user: UserResponse
    added_at: datetime
    status: MovieStatus
    intent_tags: list[str]
    note: Optional[str] = None
    watched_at: Optional[datetime] = None
    reviews: list[dict] = Field(default_factory=list)


class UpdateStatusRequest(BaseModel):
    status: MovieStatus
