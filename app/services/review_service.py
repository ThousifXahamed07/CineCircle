"""Review service for CineCircle."""

from datetime import datetime
from typing import Optional

from bson import ObjectId

from app.database import get_database


async def create_or_update_review(
    room_id: str,
    tmdb_id: int,
    user_id: str,
    room_movie_id: str,
    rating: float,
    review_text: Optional[str],
    favorite_scene: Optional[str],
    mood_tags: list[str],
    contains_spoiler: bool,
) -> dict:
    """Create or update a review for a movie in a room."""
    db = await get_database()

    review_data = {
        "room_movie_id": room_movie_id,
        "room_id": room_id,
        "tmdb_id": tmdb_id,
        "user_id": user_id,
        "rating": rating,
        "review_text": review_text,
        "favorite_scene": favorite_scene,
        "mood_tags": mood_tags,
        "contains_spoiler": contains_spoiler,
        "updated_at": datetime.utcnow(),
    }

    # Check if review already exists
    existing_review = await db.reviews.find_one(
        {
            "room_id": room_id,
            "tmdb_id": tmdb_id,
            "user_id": user_id,
        }
    )

    if existing_review:
        # Update existing review
        result = await db.reviews.update_one(
            {"_id": existing_review["_id"]},
            {"$set": review_data},
        )
        review_data["_id"] = existing_review["_id"]
    else:
        # Create new review
        review_data["created_at"] = datetime.utcnow()
        result = await db.reviews.insert_one(review_data)
        review_data["_id"] = result.inserted_id

    return review_data


async def get_reviews_for_movie(room_id: str, tmdb_id: int) -> list[dict]:
    """Get all reviews for a movie in a room."""
    db = await get_database()

    reviews = []
    cursor = db.reviews.find(
        {
            "room_id": room_id,
            "tmdb_id": tmdb_id,
        }
    )

    async for review in cursor:
        # Get user info
        user = await db.users.find_one({"_id": ObjectId(review["user_id"])})
        if user:
            review["user"] = {
                "user_id": str(user["_id"]),
                "username": user.get("username"),
                "avatar_url": user.get("avatar_url"),
            }
        reviews.append(review)

    return reviews


async def get_review_by_id(review_id: str) -> Optional[dict]:
    """Get a review by ID."""
    db = await get_database()

    review = await db.reviews.find_one({"_id": ObjectId(review_id)})

    if review:
        # Get user info
        user = await db.users.find_one({"_id": ObjectId(review["user_id"])})
        if user:
            review["user"] = {
                "user_id": str(user["_id"]),
                "username": user.get("username"),
                "avatar_url": user.get("avatar_url"),
            }

    return review


async def update_review(
    review_id: str,
    rating: Optional[float] = None,
    review_text: Optional[str] = None,
    favorite_scene: Optional[str] = None,
    mood_tags: Optional[list[str]] = None,
    contains_spoiler: Optional[bool] = None,
) -> Optional[dict]:
    """Update a review."""
    db = await get_database()

    update_data = {"updated_at": datetime.utcnow()}

    if rating is not None:
        update_data["rating"] = rating
    if review_text is not None:
        update_data["review_text"] = review_text
    if favorite_scene is not None:
        update_data["favorite_scene"] = favorite_scene
    if mood_tags is not None:
        update_data["mood_tags"] = mood_tags
    if contains_spoiler is not None:
        update_data["contains_spoiler"] = contains_spoiler

    result = await db.reviews.update_one(
        {"_id": ObjectId(review_id)},
        {"$set": update_data},
    )

    if result.modified_count > 0:
        return await get_review_by_id(review_id)

    return None


async def delete_review(review_id: str) -> bool:
    """Delete a review."""
    db = await get_database()

    result = await db.reviews.delete_one({"_id": ObjectId(review_id)})

    return result.deleted_count > 0


async def get_user_reviews(user_id: str) -> list[dict]:
    """Get all reviews written by a user across all rooms."""
    db = await get_database()

    reviews = []
    cursor = db.reviews.find({"user_id": user_id})

    async for review in cursor:
        # Get movie info
        movie_info = await db.room_movies.find_one({"_id": ObjectId(review["room_movie_id"])})
        if movie_info:
            review["movie_title"] = movie_info.get("title")
            review["movie_poster"] = movie_info.get("poster_path")

        # Get user info
        user = await db.users.find_one({"_id": ObjectId(review["user_id"])})
        if user:
            review["user"] = {
                "user_id": str(user["_id"]),
                "username": user.get("username"),
                "avatar_url": user.get("avatar_url"),
            }

        reviews.append(review)

    return reviews
