"""Insights router for CineCircle."""

from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.database import get_database
from app.dependencies.auth import get_current_user
from app.routers.rooms import ensure_room_member, get_room_or_404
from app.schemas.insights import FullInsights, PersonalInsights
from app.schemas.user import UserResponse
from app.services.insights_service import (
    get_genre_breakdown,
    get_member_stats,
    get_recommendation_trust_score,
    get_room_highlights,
    get_taste_compatibility,
    get_watch_timeline,
    get_personal_insights,
)


router = APIRouter(tags=["insights"])


@router.get("/rooms/{room_id}/insights", response_model=FullInsights)
async def get_room_insights(
    room_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> FullInsights:
    """Get comprehensive insights for a room."""
    # Verify user is room member
    room = await get_room_or_404(db, room_id)
    ensure_room_member(room, current_user.id)

    # Get all insights
    genre_breakdown = await get_genre_breakdown(room_id, db)
    member_stats = await get_member_stats(room_id, db)
    room_highlights = await get_room_highlights(room_id, db)
    watch_timeline = await get_watch_timeline(room_id, db)
    recommendation_trust = await get_recommendation_trust_score(room_id, db)

    # Calculate compatibility only if room has exactly 2 members
    compatibility = None
    if len(room.get("members", [])) == 2:
        members = room.get("members", [])
        compatibility_data = await get_taste_compatibility(
            members[0], members[1], room_id, db
        )
        compatibility = {
            "score": compatibility_data["compatibility_score"],
            "shared_genres": compatibility_data["shared_genres"],
            "rating_difference": compatibility_data["rating_difference"],
        }

    return FullInsights(
        genre_breakdown=genre_breakdown,
        member_stats=member_stats,
        room_highlights=room_highlights,
        watch_timeline=watch_timeline,
        recommendation_trust=recommendation_trust,
        compatibility=compatibility,
    )


@router.get("/rooms/{room_id}/insights/me", response_model=PersonalInsights)
async def get_my_insights(
    room_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> PersonalInsights:
    """Get personal insights for current user in this room."""
    # Verify user is room member
    room = await get_room_or_404(db, room_id)
    ensure_room_member(room, current_user.id)

    insights = await get_personal_insights(current_user.id, room_id, db)

    return PersonalInsights(
        genre_breakdown=insights["genre_breakdown"],
        avg_rating=insights["avg_rating"],
        top_mood_tags=insights["top_mood_tags"],
        recommendation_trust_score=insights["recommendation_trust_score"],
        watch_streak=insights["watch_streak"],
        movies_added=insights["movies_added"],
        movies_reviewed=insights["movies_reviewed"],
    )
