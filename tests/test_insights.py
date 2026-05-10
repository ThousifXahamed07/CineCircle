"""Tests for the insights API."""

import unittest
import uuid
from datetime import datetime, timezone

from app.database import close_mongo_connection, connect_to_mongo, get_database


class InsightsServiceTest(unittest.IsolatedAsyncioTestCase):
    """Test cases for the insights service."""

    async def asyncSetUp(self) -> None:
        """Set up test data."""
        await connect_to_mongo()
        self.db = await get_database()

        # Create test users
        self.user1_result = await self.db.users.insert_one(
            {
                "email": f"insights-user1-{uuid.uuid4().hex}@test.com",
                "username": "insights_user1",
                "hashed_password": "test_hash",
                "avatar_url": None,
                "google_id": None,
                "created_at": datetime.now(timezone.utc),
                "rooms": [],
            }
        )
        self.user1_id = str(self.user1_result.inserted_id)

        self.user2_result = await self.db.users.insert_one(
            {
                "email": f"insights-user2-{uuid.uuid4().hex}@test.com",
                "username": "insights_user2",
                "hashed_password": "test_hash",
                "avatar_url": None,
                "google_id": None,
                "created_at": datetime.now(timezone.utc),
                "rooms": [],
            }
        )
        self.user2_id = str(self.user2_result.inserted_id)

        # Create test room
        self.room_result = await self.db.rooms.insert_one(
            {
                "name": "Insights Test Room",
                "created_by": self.user1_id,
                "members": [self.user1_id, self.user2_id],
                "invite_code": f"CODE_{uuid.uuid4().hex[:6]}",
                "created_at": datetime.now(timezone.utc),
            }
        )
        self.room_id = str(self.room_result.inserted_id)

        # Create test movies
        self.movies = []
        movie_data = [
            {
                "title": "Inception",
                "tmdb_id": 27205,
                "genres": ["Sci-Fi", "Thriller"],
                "runtime": 148,
                "year": 2010,
            },
            {
                "title": "The Matrix",
                "tmdb_id": 603,
                "genres": ["Sci-Fi", "Action"],
                "runtime": 136,
                "year": 1999,
            },
            {
                "title": "Pulp Fiction",
                "tmdb_id": 680,
                "genres": ["Crime", "Drama"],
                "runtime": 154,
                "year": 1994,
            },
        ]

        for i, data in enumerate(movie_data):
            result = await self.db.room_movies.insert_one(
                {
                    "room_id": self.room_id,
                    "tmdb_id": data["tmdb_id"],
                    "title": data["title"],
                    "genres": data["genres"],
                    "runtime": data["runtime"],
                    "year": data["year"],
                    "poster_url": f"/poster{i}.jpg",
                    "added_by": self.user1_id if i % 2 == 0 else self.user2_id,
                    "added_at": datetime.now(timezone.utc),
                    "status": "watched" if i < 2 else "planned",
                    "watched_at": datetime.now(timezone.utc) if i < 2 else None,
                    "overview": f"Test movie {i}",
                    "vote_average": 8.0,
                    "intent_tags": [],
                    "note": None,
                }
            )
            self.movies.append({"_id": str(result.inserted_id), **data})

        # Create test reviews
        reviews_data = [
            {"user": self.user1_id, "movie": 0, "rating": 4.5, "tags": ["peak cinema"]},
            {
                "user": self.user2_id,
                "movie": 0,
                "rating": 5.0,
                "tags": ["peak cinema", "couldn't sleep after"],
            },
            {"user": self.user1_id, "movie": 1, "rating": 4.0, "tags": ["rewatch worthy"]},
            {"user": self.user2_id, "movie": 1, "rating": 3.5, "tags": ["underrated gem"]},
        ]

        for review in reviews_data:
            await self.db.reviews.insert_one(
                {
                    "room_id": self.room_id,
                    "room_movie_id": self.movies[review["movie"]]["_id"],
                    "tmdb_id": self.movies[review["movie"]]["tmdb_id"],
                    "user_id": review["user"],
                    "rating": review["rating"],
                    "review_text": f"Great movie! Rating: {review['rating']}",
                    "favorite_scene": "Opening scene",
                    "mood_tags": review["tags"],
                    "contains_spoiler": False,
                    "created_at": datetime.now(timezone.utc),
                    "updated_at": datetime.now(timezone.utc),
                }
            )

    async def asyncTearDown(self) -> None:
        """Clean up test data."""
        await self.db.users.delete_many(
            {
                "_id": {
                    "$in": [
                        self.user1_result.inserted_id,
                        self.user2_result.inserted_id,
                    ]
                }
            }
        )
        await self.db.rooms.delete_one({"_id": self.room_result.inserted_id})
        await self.db.room_movies.delete_many({"room_id": self.room_id})
        await self.db.reviews.delete_many({"room_id": self.room_id})
        await close_mongo_connection()

    async def test_genre_breakdown(self) -> None:
        """Test genre breakdown aggregation."""
        from app.services.insights_service import get_genre_breakdown

        result = await get_genre_breakdown(self.room_id, self.db)
        self.assertIsInstance(result, list)
        self.assertGreater(len(result), 0)

        # Check structure
        for item in result:
            self.assertIn("genre", item)
            self.assertIn("count", item)
            self.assertIn("percentage", item)
            self.assertIsInstance(item["genre"], str)
            self.assertIsInstance(item["count"], int)
            self.assertIsInstance(item["percentage"], float)

    async def test_member_stats(self) -> None:
        """Test member statistics."""
        from app.services.insights_service import get_member_stats

        result = await get_member_stats(self.room_id, self.db)
        self.assertEqual(len(result), 2)

        for stat in result:
            self.assertIn("user", stat)
            self.assertIn("movies_added", stat)
            self.assertIn("movies_watched", stat)
            self.assertIn("avg_rating", stat)
            self.assertIn("total_reviews", stat)

    async def test_room_highlights(self) -> None:
        """Test room highlights."""
        from app.services.insights_service import get_room_highlights

        result = await get_room_highlights(self.room_id, self.db)
        self.assertIsInstance(result, dict)
        self.assertIn("highest_rated_movie", result)
        self.assertIn("most_added_genre", result)
        self.assertIn("total_watch_hours", result)

    async def test_watch_timeline(self) -> None:
        """Test watch timeline."""
        from app.services.insights_service import get_watch_timeline

        result = await get_watch_timeline(self.room_id, self.db)
        self.assertIsInstance(result, list)

        for item in result:
            self.assertIn("month", item)
            self.assertIn("count", item)

    async def test_recommendation_trust_score(self) -> None:
        """Test recommendation trust score."""
        from app.services.insights_service import get_recommendation_trust_score

        result = await get_recommendation_trust_score(self.room_id, self.db)
        self.assertEqual(len(result), 2)

        for item in result:
            self.assertIn("user", item)
            self.assertIn("avg_rating_received", item)
            self.assertIn("movies_recommended", item)

    async def test_personal_insights(self) -> None:
        """Test personal insights."""
        from app.services.insights_service import get_personal_insights

        result = await get_personal_insights(self.user1_id, self.room_id, self.db)

        self.assertIn("genre_breakdown", result)
        self.assertIn("avg_rating", result)
        self.assertIn("top_mood_tags", result)
        self.assertIn("recommendation_trust_score", result)
        self.assertIn("watch_streak", result)
