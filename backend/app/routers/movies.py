from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.database import get_database
from app.dependencies.auth import get_current_user, user_to_response
from app.exceptions import MovieAlreadyInBucket
from app.routers.rooms import ensure_room_member, get_room_or_404
from app.schemas.movie import (
    AddMovieRequest,
    MovieResponse,
    MovieSearchResult,
    MovieStatus,
    UpdateStatusRequest,
)
from app.schemas.review import (
    ReviewCreate,
    ReviewResponse,
    ReviewUpdate,
    SUGGESTED_MOOD_TAGS,
)
from app.schemas.user import UserResponse
from app.services import tmdb_service
from app.services.review_service import (
    create_or_update_review,
    delete_review,
    get_review_by_id,
    get_reviews_for_movie,
    get_user_reviews,
    update_review,
)
from app.utils.pagination import PaginatedResponse, PaginationParams


router = APIRouter(tags=["movies"])
limiter = Limiter(key_func=get_remote_address)


def parse_movie_id(movie_id: str) -> ObjectId:
    if not ObjectId.is_valid(movie_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Movie not found",
        )
    return ObjectId(movie_id)


async def get_room_for_member(
    db: AsyncIOMotorDatabase,
    room_id: str,
    user_id: str,
) -> dict:
    try:
        room = await get_room_or_404(db, room_id)
    except HTTPException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Room not found: {room_id}",
        ) from e
    
    try:
        ensure_room_member(room, user_id)
    except HTTPException as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this room",
        ) from e
    
    return room


async def get_room_movie_or_404(
    db: AsyncIOMotorDatabase,
    room_id: str,
    movie_id: str,
) -> dict:
    movie = await db.room_movies.find_one(
        {"_id": parse_movie_id(movie_id), "room_id": room_id}
    )
    if movie is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Movie not found",
        )
    return movie


async def movie_to_response(
    db: AsyncIOMotorDatabase,
    movie: dict,
    include_reviews: bool = False,
) -> MovieResponse:
    user = await db.users.find_one({"_id": ObjectId(movie["added_by"])})
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User who added this movie was not found",
        )

    reviews = []
    if include_reviews:
        reviews = await db.reviews.find(
            {"room_movie_id": str(movie["_id"])}
        ).to_list(length=None)
        reviews = [{**review, "_id": str(review["_id"])} for review in reviews]

    return MovieResponse(
        id=str(movie["_id"]),
        room_id=movie["room_id"],
        tmdb_id=movie["tmdb_id"],
        title=movie["title"],
        poster_url=movie.get("poster_url"),
        year=movie.get("year"),
        genres=movie.get("genres", []),
        runtime=movie.get("runtime"),
        overview=movie.get("overview", ""),
        vote_average=movie.get("vote_average", 0),
        added_by=movie["added_by"],
        added_by_user=user_to_response(user),
        added_at=movie["added_at"],
        status=movie["status"],
        intent_tags=movie.get("intent_tags", []),
        note=movie.get("note"),
        watched_at=movie.get("watched_at"),
        reviews=reviews,
    )


@router.get("/movies/search", response_model=list[MovieSearchResult])
@limiter.limit("30/minute")
async def search_movies(
    request: Request,
    q: str = Query(..., min_length=1),
) -> list[MovieSearchResult]:
    return await tmdb_service.search_movies(q)


@router.post(
    "/rooms/{room_id}/movies",
    response_model=MovieResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_movie_to_room(
    room_id: str,
    add_movie: AddMovieRequest,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> MovieResponse:
    await get_room_for_member(db, room_id, current_user.id)

    existing_movie = await db.room_movies.find_one(
        {"room_id": room_id, "tmdb_id": add_movie.tmdb_id}
    )
    if existing_movie is not None:
        raise MovieAlreadyInBucket()

    movie_details = await tmdb_service.get_movie_details(add_movie.tmdb_id)
    movie_doc = {
        "room_id": room_id,
        "tmdb_id": movie_details.tmdb_id,
        "title": movie_details.title,
        "poster_url": movie_details.poster_url,
        "year": movie_details.year,
        "genres": movie_details.genres,
        "runtime": movie_details.runtime,
        "overview": movie_details.overview,
        "vote_average": movie_details.vote_average,
        "added_by": current_user.id,
        "added_at": datetime.now(timezone.utc),
        "status": "planned",
        "intent_tags": add_movie.intent_tags,
        "note": add_movie.note,
        "watched_at": None,
    }

    result = await db.room_movies.insert_one(movie_doc)
    movie_doc["_id"] = result.inserted_id
    return await movie_to_response(db, movie_doc)


@router.get("/rooms/{room_id}/movies")
async def list_room_movies(
    room_id: str,
    status_filter: Optional[MovieStatus] = Query(default=None, alias="status"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> PaginatedResponse:
    await get_room_for_member(db, room_id, current_user.id)

    query = {"room_id": room_id}
    if status_filter:
        query["status"] = status_filter

    pagination = PaginationParams(page=page, limit=limit)

    # Get total count
    total = await db.room_movies.count_documents(query)

    # Get paginated results
    movies = (
        await db.room_movies.find(query)
        .sort("added_at", -1)
        .skip(pagination.skip)
        .limit(pagination.limit)
        .to_list(length=None)
    )

    movie_responses = [await movie_to_response(db, movie) for movie in movies]

    return PaginatedResponse(
        data=movie_responses,
        total=total,
        page=page,
        limit=limit,
    )


@router.get("/rooms/{room_id}/movies/{movie_id}", response_model=MovieResponse)
async def get_room_movie(
    room_id: str,
    movie_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> MovieResponse:
    await get_room_for_member(db, room_id, current_user.id)
    movie = await get_room_movie_or_404(db, room_id, movie_id)
    return await movie_to_response(db, movie, include_reviews=True)


@router.patch("/rooms/{room_id}/movies/{movie_id}/status", response_model=MovieResponse)
async def update_movie_status(
    room_id: str,
    movie_id: str,
    update_status: UpdateStatusRequest,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> MovieResponse:
    await get_room_for_member(db, room_id, current_user.id)
    movie = await get_room_movie_or_404(db, room_id, movie_id)

    update_doc = {"status": update_status.status}
    if update_status.status == "watched":
        update_doc["watched_at"] = datetime.now(timezone.utc)
    else:
        update_doc["watched_at"] = None

    await db.room_movies.update_one({"_id": movie["_id"]}, {"$set": update_doc})
    movie.update(update_doc)
    return await movie_to_response(db, movie)


@router.delete("/rooms/{room_id}/movies/{movie_id}")
async def delete_room_movie(
    room_id: str,
    movie_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> dict[str, str]:
    room = await get_room_for_member(db, room_id, current_user.id)
    movie = await get_room_movie_or_404(db, room_id, movie_id)

    if movie["added_by"] != current_user.id and room["created_by"] != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the person who added this movie or the room creator can delete it",
        )

    await db.room_movies.delete_one({"_id": movie["_id"]})
    return {"detail": "Movie removed from room"}


# Review Endpoints


def format_review_response(review: dict) -> ReviewResponse:
    """Convert review document to ReviewResponse."""
    return ReviewResponse(
        id=str(review["_id"]),
        room_movie_id=review["room_movie_id"],
        room_id=review["room_id"],
        tmdb_id=review["tmdb_id"],
        rating=review["rating"],
        review_text=review.get("review_text"),
        favorite_scene=review.get("favorite_scene"),
        mood_tags=review.get("mood_tags", []),
        contains_spoiler=review.get("contains_spoiler", False),
        created_at=review["created_at"].isoformat(),
        updated_at=review["updated_at"].isoformat(),
        user=review.get("user"),
    )


@router.post(
    "/rooms/{room_id}/movies/{movie_id}/reviews",
    response_model=ReviewResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_review(
    room_id: str,
    movie_id: str,
    review_data: ReviewCreate,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> ReviewResponse:
    """Create or update a review for a movie."""
    await get_room_for_member(db, room_id, current_user.id)
    movie = await get_room_movie_or_404(db, room_id, movie_id)

    # If movie status is not "watched", auto-set it to "watched"
    if movie["status"] != "watched":
        await db.room_movies.update_one(
            {"_id": movie["_id"]},
            {
                "$set": {
                    "status": "watched",
                    "watched_at": datetime.now(timezone.utc),
                }
            },
        )

    # Create or update review
    review = await create_or_update_review(
        room_id=room_id,
        tmdb_id=movie["tmdb_id"],
        user_id=current_user.id,
        room_movie_id=str(movie["_id"]),
        rating=review_data.rating,
        review_text=review_data.review_text,
        favorite_scene=review_data.favorite_scene,
        mood_tags=review_data.mood_tags,
        contains_spoiler=review_data.contains_spoiler,
    )

    # Get user info
    user = await db.users.find_one({"_id": ObjectId(current_user.id)})
    if user:
        review["user"] = {
            "user_id": str(user["_id"]),
            "username": user.get("username"),
            "avatar_url": user.get("avatar_url"),
        }

    return format_review_response(review)


@router.get(
    "/rooms/{room_id}/movies/{movie_id}/reviews",
    response_model=list[ReviewResponse],
)
async def list_reviews(
    room_id: str,
    movie_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> list[ReviewResponse]:
    """Get all reviews for a movie in a room."""
    await get_room_for_member(db, room_id, current_user.id)
    await get_room_movie_or_404(db, room_id, movie_id)

    movie = await db.room_movies.find_one({"_id": ObjectId(movie_id)})
    reviews = await get_reviews_for_movie(room_id, movie["tmdb_id"])

    return [format_review_response(review) for review in reviews]


@router.put(
    "/rooms/{room_id}/movies/{movie_id}/reviews/{review_id}",
    response_model=ReviewResponse,
)
async def update_review_endpoint(
    room_id: str,
    movie_id: str,
    review_id: str,
    review_data: ReviewUpdate,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> ReviewResponse:
    """Update a review. Only the review author can edit."""
    await get_room_for_member(db, room_id, current_user.id)
    await get_room_movie_or_404(db, room_id, movie_id)

    # Check if review exists and user is author
    review = await get_review_by_id(review_id)
    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found",
        )

    if review["user_id"] != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the review author can edit this review",
        )

    # Update review
    updated_review = await update_review(
        review_id,
        rating=review_data.rating,
        review_text=review_data.review_text,
        favorite_scene=review_data.favorite_scene,
        mood_tags=review_data.mood_tags,
        contains_spoiler=review_data.contains_spoiler,
    )

    if not updated_review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found",
        )

    return format_review_response(updated_review)


@router.delete("/rooms/{room_id}/movies/{movie_id}/reviews/{review_id}")
async def delete_review_endpoint(
    room_id: str,
    movie_id: str,
    review_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> dict[str, str]:
    """Delete a review. Only review author can delete."""
    await get_room_for_member(db, room_id, current_user.id)
    await get_room_movie_or_404(db, room_id, movie_id)

    # Check if review exists and user is author
    review = await get_review_by_id(review_id)
    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found",
        )

    if review["user_id"] != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the review author can delete this review",
        )

    success = await delete_review(review_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete review",
        )

    return {"detail": "Review deleted successfully"}


@router.get("/users/me/reviews")
async def get_user_reviews_endpoint(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> PaginatedResponse:
    """Get all reviews written by current user across all rooms."""
    pagination = PaginationParams(page=page, limit=limit)

    # Get total count
    total = await db.reviews.count_documents({"user_id": current_user.id})

    # Get paginated results
    reviews = (
        await db.reviews.find({"user_id": current_user.id})
        .sort("created_at", -1)
        .skip(pagination.skip)
        .limit(pagination.limit)
        .to_list(length=None)
    )

    # Enrich reviews with movie info
    for review in reviews:
        movie_info = await db.room_movies.find_one(
            {"_id": ObjectId(review["room_movie_id"])}
        )
        if movie_info:
            review["movie_title"] = movie_info.get("title")
            review["movie_poster"] = movie_info.get("poster_path")

        user = await db.users.find_one({"_id": ObjectId(review["user_id"])})
        if user:
            review["user"] = {
                "user_id": str(user["_id"]),
                "username": user.get("username"),
                "avatar_url": user.get("avatar_url"),
            }

    return PaginatedResponse(
        data=reviews,
        total=total,
        page=page,
        limit=limit,
    )


@router.get("/mood-tags")
async def get_mood_tags() -> list[str]:
    """Get suggested mood tags."""
    return SUGGESTED_MOOD_TAGS
