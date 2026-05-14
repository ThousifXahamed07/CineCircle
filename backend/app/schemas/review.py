"""Review schemas for CineCircle API."""

from typing import Optional

from pydantic import BaseModel, Field, field_validator


class ReviewCreate(BaseModel):
    """Schema for creating a review."""

    rating: float = Field(..., ge=0.5, le=5.0, description="Rating from 0.5 to 5.0")
    review_text: Optional[str] = Field(None, max_length=500)
    favorite_scene: Optional[str] = Field(None, max_length=200)
    mood_tags: list[str] = Field(default_factory=list, max_length=5)
    contains_spoiler: bool = False

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, v: float) -> float:
        """Validate rating is in increments of 0.5."""
        if (v * 10) % 5 != 0:
            raise ValueError("Rating must be in increments of 0.5")
        return v

    @field_validator("review_text")
    @classmethod
    def validate_review_text(cls, v: Optional[str]) -> Optional[str]:
        """Strip and sanitize review text."""
        if v:
            return v.strip()
        return v

    @field_validator("favorite_scene")
    @classmethod
    def validate_favorite_scene(cls, v: Optional[str]) -> Optional[str]:
        """Strip favorite scene."""
        if v:
            return v.strip()
        return v

    @field_validator("mood_tags")
    @classmethod
    def validate_mood_tags(cls, v: list[str]) -> list[str]:
        """Validate mood tags list has max 5 items."""
        if len(v) > 5:
            raise ValueError("Maximum 5 mood tags allowed")
        return v


class ReviewUpdate(BaseModel):
    """Schema for updating a review."""

    rating: Optional[float] = Field(None, ge=0.5, le=5.0)
    review_text: Optional[str] = Field(None, max_length=500)
    favorite_scene: Optional[str] = Field(None, max_length=200)
    mood_tags: Optional[list[str]] = Field(None, max_length=5)
    contains_spoiler: Optional[bool] = None

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, v: Optional[float]) -> Optional[float]:
        """Validate rating is in increments of 0.5."""
        if v is not None and (v * 10) % 5 != 0:
            raise ValueError("Rating must be in increments of 0.5")
        return v

    @field_validator("mood_tags")
    @classmethod
    def validate_mood_tags(cls, v: Optional[list[str]]) -> Optional[list[str]]:
        """Validate mood tags list has max 5 items."""
        if v is not None and len(v) > 5:
            raise ValueError("Maximum 5 mood tags allowed")
        return v


class UserInfo(BaseModel):
    """Basic user information for review response."""

    user_id: str
    username: str
    avatar_url: Optional[str] = None


class ReviewResponse(BaseModel):
    """Schema for review response with user info."""

    id: str = Field(..., alias="_id")
    room_movie_id: str
    room_id: str
    tmdb_id: int
    rating: float
    review_text: Optional[str] = None
    favorite_scene: Optional[str] = None
    mood_tags: list[str]
    contains_spoiler: bool
    created_at: str
    updated_at: str
    user: UserInfo

    class Config:
        """Pydantic config."""

        populate_by_name = True


# Predefined mood tags to suggest
SUGGESTED_MOOD_TAGS = [
    "peak cinema",
    "felt empty after",
    "Sunday rain vibe",
    "watch with someone",
    "rewatch worthy",
    "overrated tbh",
    "underrated gem",
    "cried ugly",
    "couldn't sleep after",
    "showed my parents",
    "changed my perspective",
]
