"""Insights API schemas."""

from typing import Optional

from pydantic import BaseModel

from app.schemas.user import UserResponse


class GenreBreakdown(BaseModel):
    """Genre breakdown item."""

    genre: str
    count: int
    percentage: float


class MemberStat(BaseModel):
    """Member statistics."""

    user: UserResponse
    movies_added: int
    movies_watched: int
    avg_rating: float
    top_genre: Optional[str] = None
    total_reviews: int
    favorite_mood_tag: Optional[str] = None


class MovieHighlight(BaseModel):
    """Movie highlight information."""

    title: str
    tmdb_id: int
    rating: Optional[float] = None
    rating_spread: Optional[float] = None
    days_to_watch: Optional[float] = None


class Recommender(BaseModel):
    """Recommender information."""

    user_id: str
    username: str
    movies_added: int


class RoomHighlights(BaseModel):
    """Room highlights."""

    highest_rated_movie: Optional[MovieHighlight] = None
    most_controversial_movie: Optional[MovieHighlight] = None
    most_added_genre: Optional[str] = None
    most_active_recommender: Optional[Recommender] = None
    total_watch_hours: float
    fastest_watched: Optional[MovieHighlight] = None


class WatchTimelineItem(BaseModel):
    """Watch timeline item."""

    month: str
    count: int


class TrustScoreItem(BaseModel):
    """Recommendation trust score item."""

    user: UserResponse
    avg_rating_received: float
    movies_recommended: int


class CompatibilityScore(BaseModel):
    """Taste compatibility between two members."""

    compatibility_score: float
    shared_genres: list[str]
    rating_difference: float


class FullInsights(BaseModel):
    """Complete room insights."""

    genre_breakdown: list[GenreBreakdown]
    member_stats: list[MemberStat]
    room_highlights: RoomHighlights
    watch_timeline: list[WatchTimelineItem]
    recommendation_trust: list[TrustScoreItem]
    compatibility: Optional[CompatibilityScore] = None


class GenreInsight(BaseModel):
    """Genre insight for personal insights."""

    genre: str
    count: int
    avg_rating: float


class MoodTagInsight(BaseModel):
    """Mood tag insight."""

    tag: str
    count: int


class PersonalInsights(BaseModel):
    """Personal insights for a user in a room."""

    genre_breakdown: list[GenreInsight]
    avg_rating: float
    top_mood_tags: list[MoodTagInsight]
    recommendation_trust_score: float
    watch_streak: int
    movies_added: int
    movies_reviewed: int
