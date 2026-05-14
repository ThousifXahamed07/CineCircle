"""Tests for the reviews system."""

import unittest
import uuid
from datetime import datetime, timezone

from app.database import close_mongo_connection, connect_to_mongo, get_database


class ReviewsSystemTest(unittest.IsolatedAsyncioTestCase):
    """Test the complete reviews system."""

    async def asyncSetUp(self) -> None:
        """Set up test fixtures."""
        await connect_to_mongo()
        self.db = await get_database()

    async def asyncTearDown(self) -> None:
        """Clean up after tests."""
        await close_mongo_connection()

    async def test_01_create_review(self) -> None:
        """Test creating a review."""
        # Create test user
        user_result = await self.db.users.insert_one(
            {
                "email": f"test-review-{uuid.uuid4().hex}@test.com",
                "username": "review_tester",
                "hashed_password": "test_hash",
                "avatar_url": None,
                "google_id": None,
                "created_at": datetime.now(timezone.utc),
                "rooms": [],
            }
        )
        test_user_id = str(user_result.inserted_id)

        # Create test room
        room_result = await self.db.rooms.insert_one(
            {
                "name": "Test Review Room",
                "created_by": test_user_id,
                "members": [test_user_id],
                "invite_code": f"CODE_{uuid.uuid4().hex[:6]}",
                "created_at": datetime.now(timezone.utc),
            }
        )
        room_id = str(room_result.inserted_id)

        # Create test room_movie
        tmdb_id = 550
        movie_result = await self.db.room_movies.insert_one(
            {
                "room_id": room_id,
                "tmdb_id": tmdb_id,
                "title": "Fight Club",
                "poster_url": "/test_poster.jpg",
                "year": 1999,
                "genres": ["Drama", "Thriller"],
                "runtime": 139,
                "overview": "Test overview",
                "vote_average": 8.8,
                "added_by": test_user_id,
                "added_at": datetime.now(timezone.utc),
                "status": "planned",
                "intent_tags": [],
                "note": None,
                "watched_at": None,
            }
        )
        room_movie_id = str(movie_result.inserted_id)

        # Create review
        review_result = await self.db.reviews.insert_one(
            {
                "room_movie_id": room_movie_id,
                "room_id": room_id,
                "tmdb_id": tmdb_id,
                "user_id": test_user_id,
                "rating": 4.5,
                "review_text": "Mind-bending masterpiece!",
                "favorite_scene": "The twist ending",
                "mood_tags": ["peak cinema", "couldn't sleep after"],
                "contains_spoiler": False,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }
        )

        # Verify
        review = await self.db.reviews.find_one({"_id": review_result.inserted_id})
        self.assertIsNotNone(review)
        self.assertEqual(review["rating"], 4.5)
        self.assertEqual(review["review_text"], "Mind-bending masterpiece!")

        # Cleanup
        await self.db.reviews.delete_one({"_id": review_result.inserted_id})
        await self.db.room_movies.delete_one({"_id": movie_result.inserted_id})
        await self.db.rooms.delete_one({"_id": room_result.inserted_id})
        await self.db.users.delete_one({"_id": user_result.inserted_id})

    async def test_02_update_review(self) -> None:
        """Test updating a review."""
        # Create test data
        user_result = await self.db.users.insert_one(
            {
                "email": f"test-review-{uuid.uuid4().hex}@test.com",
                "username": "review_tester",
                "hashed_password": "test_hash",
                "avatar_url": None,
                "google_id": None,
                "created_at": datetime.now(timezone.utc),
                "rooms": [],
            }
        )
        test_user_id = str(user_result.inserted_id)

        room_result = await self.db.rooms.insert_one(
            {
                "name": "Test Review Room",
                "created_by": test_user_id,
                "members": [test_user_id],
                "invite_code": f"CODE_{uuid.uuid4().hex[:6]}",
                "created_at": datetime.now(timezone.utc),
            }
        )
        room_id = str(room_result.inserted_id)

        tmdb_id = 550
        movie_result = await self.db.room_movies.insert_one(
            {
                "room_id": room_id,
                "tmdb_id": tmdb_id,
                "title": "Fight Club",
                "poster_url": "/test_poster.jpg",
                "year": 1999,
                "genres": ["Drama", "Thriller"],
                "runtime": 139,
                "overview": "Test overview",
                "vote_average": 8.8,
                "added_by": test_user_id,
                "added_at": datetime.now(timezone.utc),
                "status": "planned",
                "intent_tags": [],
                "note": None,
                "watched_at": None,
            }
        )
        room_movie_id = str(movie_result.inserted_id)

        review_result = await self.db.reviews.insert_one(
            {
                "room_movie_id": room_movie_id,
                "room_id": room_id,
                "tmdb_id": tmdb_id,
                "user_id": test_user_id,
                "rating": 4.5,
                "review_text": "Mind-bending masterpiece!",
                "favorite_scene": "The twist ending",
                "mood_tags": ["peak cinema"],
                "contains_spoiler": False,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }
        )
        review_id = review_result.inserted_id

        # Update review
        await self.db.reviews.update_one(
            {"_id": review_id},
            {
                "$set": {
                    "rating": 5.0,
                    "review_text": "Absolutely perfect!",
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )

        # Verify
        updated_review = await self.db.reviews.find_one({"_id": review_id})
        self.assertEqual(updated_review["rating"], 5.0)
        self.assertEqual(updated_review["review_text"], "Absolutely perfect!")

        # Cleanup
        await self.db.reviews.delete_one({"_id": review_id})
        await self.db.room_movies.delete_one({"_id": movie_result.inserted_id})
        await self.db.rooms.delete_one({"_id": room_result.inserted_id})
        await self.db.users.delete_one({"_id": user_result.inserted_id})

    async def test_03_unique_index_constraint(self) -> None:
        """Test unique index constraint (one review per user per movie per room)."""
        # Create test data
        user_result = await self.db.users.insert_one(
            {
                "email": f"test-review-{uuid.uuid4().hex}@test.com",
                "username": "review_tester",
                "hashed_password": "test_hash",
                "avatar_url": None,
                "google_id": None,
                "created_at": datetime.now(timezone.utc),
                "rooms": [],
            }
        )
        test_user_id = str(user_result.inserted_id)

        room_result = await self.db.rooms.insert_one(
            {
                "name": "Test Review Room",
                "created_by": test_user_id,
                "members": [test_user_id],
                "invite_code": f"CODE_{uuid.uuid4().hex[:6]}",
                "created_at": datetime.now(timezone.utc),
            }
        )
        room_id = str(room_result.inserted_id)

        tmdb_id = 550
        movie_result = await self.db.room_movies.insert_one(
            {
                "room_id": room_id,
                "tmdb_id": tmdb_id,
                "title": "Fight Club",
                "poster_url": "/test_poster.jpg",
                "year": 1999,
                "genres": ["Drama", "Thriller"],
                "runtime": 139,
                "overview": "Test overview",
                "vote_average": 8.8,
                "added_by": test_user_id,
                "added_at": datetime.now(timezone.utc),
                "status": "planned",
                "intent_tags": [],
                "note": None,
                "watched_at": None,
            }
        )
        room_movie_id = str(movie_result.inserted_id)

        review_result = await self.db.reviews.insert_one(
            {
                "room_movie_id": room_movie_id,
                "room_id": room_id,
                "tmdb_id": tmdb_id,
                "user_id": test_user_id,
                "rating": 4.5,
                "review_text": "Mind-bending!",
                "favorite_scene": "The twist",
                "mood_tags": ["peak cinema"],
                "contains_spoiler": False,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }
        )

        # Try to insert duplicate review - should fail
        with self.assertRaises(Exception):
            await self.db.reviews.insert_one(
                {
                    "room_movie_id": room_movie_id,
                    "room_id": room_id,
                    "tmdb_id": tmdb_id,
                    "user_id": test_user_id,
                    "rating": 3.0,
                    "review_text": "Different review",
                    "favorite_scene": None,
                    "mood_tags": [],
                    "contains_spoiler": False,
                    "created_at": datetime.now(timezone.utc),
                    "updated_at": datetime.now(timezone.utc),
                }
            )

        # Cleanup
        await self.db.reviews.delete_one({"_id": review_result.inserted_id})
        await self.db.room_movies.delete_one({"_id": movie_result.inserted_id})
        await self.db.rooms.delete_one({"_id": room_result.inserted_id})
        await self.db.users.delete_one({"_id": user_result.inserted_id})
