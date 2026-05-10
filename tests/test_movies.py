import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from bson import ObjectId
from fastapi import HTTPException, status

from app.database import close_mongo_connection, connect_to_mongo, get_database
from app.dependencies.auth import user_to_response
from app.routers.movies import (
    add_movie_to_room,
    delete_room_movie,
    get_room_movie,
    list_room_movies,
    update_movie_status,
)
from app.routers.rooms import create_room
from app.schemas.movie import AddMovieRequest, MovieDetail, UpdateStatusRequest
from app.schemas.room import RoomCreate


class MovieBucketFeatureTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        await connect_to_mongo()
        self.db = await get_database()
        self.created_user_ids = []
        self.created_room_ids = []
        self.created_movie_ids = []

        self.creator = await self.create_user("creator")
        self.friend = await self.create_user("friend")
        self.outsider = await self.create_user("outsider")
        self.room = await create_room(
            RoomCreate(name="Movie Bucket", cover_emoji="🎥"),
            self.creator,
            self.db,
        )
        self.created_room_ids.append(self.room.id)

        await self.db.rooms.update_one(
            {"_id": ObjectId(self.room.id)},
            {"$addToSet": {"members": self.friend.id}},
        )
        await self.db.users.update_one(
            {"_id": ObjectId(self.friend.id)},
            {"$addToSet": {"rooms": self.room.id}},
        )

    async def asyncTearDown(self) -> None:
        for movie_id in self.created_movie_ids:
            await self.db.room_movies.delete_one({"_id": ObjectId(movie_id)})

        for room_id in self.created_room_ids:
            await self.db.rooms.delete_one({"_id": ObjectId(room_id)})

        for user_id in self.created_user_ids:
            await self.db.users.delete_one({"_id": user_id})

        await close_mongo_connection()

    async def create_user(self, label: str):
        email = f"movies-{label}-{uuid.uuid4().hex}@cinecircle.test"
        result = await self.db.users.insert_one(
            {
                "email": email,
                "username": f"movies_{label}",
                "hashed_password": "test_hash",
                "avatar_url": None,
                "google_id": None,
                "created_at": datetime.now(timezone.utc),
                "rooms": [],
            }
        )
        self.created_user_ids.append(result.inserted_id)
        user = await self.db.users.find_one({"_id": result.inserted_id})
        return user_to_response(user)

    def fake_movie_details(self) -> MovieDetail:
        return MovieDetail(
            tmdb_id=27205,
            title="Inception",
            year=2010,
            poster_url="https://image.tmdb.org/t/p/w500/poster.jpg",
            overview="A thief enters dreams.",
            genres=["Action", "Science Fiction"],
            vote_average=8.4,
            runtime=148,
            original_language="en",
        )

    async def test_movie_bucket_lifecycle(self) -> None:
        with patch(
            "app.routers.movies.tmdb_service.get_movie_details",
            new=AsyncMock(return_value=self.fake_movie_details()),
        ):
            movie = await add_movie_to_room(
                self.room.id,
                AddMovieRequest(
                    tmdb_id=27205,
                    intent_tags=["mind_bending", "cult_classic"],
                    note="For Saturday night",
                ),
                self.creator,
                self.db,
            )

        self.created_movie_ids.append(movie.id)
        self.assertEqual(movie.title, "Inception")
        self.assertEqual(movie.status, "planned")
        self.assertEqual(movie.added_by, self.creator.id)
        self.assertEqual(movie.added_by_user.id, self.creator.id)
        self.assertEqual(movie.intent_tags, ["mind_bending", "cult_classic"])
        self.assertIsNone(movie.watched_at)

        from app.exceptions import MovieAlreadyInBucket
        with self.assertRaises(MovieAlreadyInBucket) as duplicate:
            with patch(
                "app.routers.movies.tmdb_service.get_movie_details",
                new=AsyncMock(return_value=self.fake_movie_details()),
            ):
                await add_movie_to_room(
                    self.room.id,
                    AddMovieRequest(tmdb_id=27205),
                    self.friend,
                    self.db,
                )
        self.assertEqual(duplicate.exception.status_code, 409)

        planned_movies_response = await list_room_movies(
            self.room.id,
            "planned",
            page=1,
            limit=20,
            current_user=self.friend,
            db=self.db,
        )
        # Extract data from paginated response (PaginatedResponse is a Pydantic model)
        planned_movies = planned_movies_response.data if hasattr(planned_movies_response, 'data') else planned_movies_response
        self.assertEqual([listed_movie.id for listed_movie in planned_movies], [movie.id])

        with self.assertRaises(HTTPException) as forbidden_list:
            await list_room_movies(self.room.id, None, page=1, limit=20, current_user=self.outsider, db=self.db)
        self.assertEqual(forbidden_list.exception.status_code, status.HTTP_403_FORBIDDEN)

        updated_movie = await update_movie_status(
            self.room.id,
            movie.id,
            UpdateStatusRequest(status="watched"),
            self.friend,
            self.db,
        )
        self.assertEqual(updated_movie.status, "watched")
        self.assertIsNotNone(updated_movie.watched_at)

        fetched_movie = await get_room_movie(self.room.id, movie.id, self.creator, self.db)
        self.assertEqual(fetched_movie.id, movie.id)
        self.assertEqual(fetched_movie.reviews, [])

        with self.assertRaises(HTTPException) as forbidden_delete:
            await delete_room_movie(self.room.id, movie.id, self.friend, self.db)
        self.assertEqual(forbidden_delete.exception.status_code, status.HTTP_403_FORBIDDEN)

        delete_response = await delete_room_movie(
            self.room.id,
            movie.id,
            self.creator,
            self.db,
        )
        self.assertEqual(delete_response, {"detail": "Movie removed from room"})
        self.created_movie_ids.remove(movie.id)

        deleted_movie = await self.db.room_movies.find_one({"_id": ObjectId(movie.id)})
        self.assertIsNone(deleted_movie)


if __name__ == "__main__":
    unittest.main()
