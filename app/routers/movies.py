from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.database import get_database
from app.dependencies.auth import get_current_user, user_to_response
from app.routers.rooms import ensure_room_member, get_room_or_404
from app.schemas.movie import (
    AddMovieRequest,
    MovieResponse,
    MovieSearchResult,
    MovieStatus,
    UpdateStatusRequest,
)
from app.schemas.user import UserResponse
from app.services import tmdb_service


router = APIRouter(tags=["movies"])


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
    room = await get_room_or_404(db, room_id)
    ensure_room_member(room, user_id)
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
async def search_movies(q: str = Query(..., min_length=1)) -> list[MovieSearchResult]:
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
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Movie is already in this room bucket",
        )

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


@router.get("/rooms/{room_id}/movies", response_model=list[MovieResponse])
async def list_room_movies(
    room_id: str,
    status_filter: Optional[MovieStatus] = Query(default=None, alias="status"),
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> list[MovieResponse]:
    await get_room_for_member(db, room_id, current_user.id)

    query = {"room_id": room_id}
    if status_filter:
        query["status"] = status_filter

    movies = await db.room_movies.find(query).sort("added_at", -1).to_list(length=None)
    return [await movie_to_response(db, movie) for movie in movies]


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
