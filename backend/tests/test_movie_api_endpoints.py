import unittest
import uuid
from unittest.mock import AsyncMock, patch

from bson import ObjectId
import certifi
from fastapi.testclient import TestClient
from pymongo import MongoClient

from app.config import settings
from app.main import app
from app.schemas.movie import MovieDetail, MovieSearchResult


class MovieAPIEndpointsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.client.__enter__()
        self.mongo_client = MongoClient(settings.MONGODB_URL, tlsCAFile=certifi.where())
        self.db = self.mongo_client[settings.DB_NAME]
        self.created_room_ids = []
        self.created_movie_ids = []
        self.created_user_ids = []

    def tearDown(self) -> None:
        for movie_id in self.created_movie_ids:
            self.db.room_movies.delete_one({"_id": ObjectId(movie_id)})

        for room_id in self.created_room_ids:
            self.db.rooms.delete_one({"_id": ObjectId(room_id)})

        for user_id in self.created_user_ids:
            self.db.users.delete_one({"_id": ObjectId(user_id)})

        self.mongo_client.close()
        self.client.__exit__(None, None, None)

    def auth_headers(self) -> dict[str, str]:
        email = f"api-movie-{uuid.uuid4().hex}@cinecircle.test"
        register_response = self.client.post(
            "/api/auth/register",
            json={
                "email": email,
                "username": "api_movie_user",
                "password": "StrongPass123",
            },
        )
        self.assertEqual(register_response.status_code, 201, register_response.text)

        user = self.db.users.find_one({"email": email})
        self.created_user_ids.append(str(user["_id"]))

        login_response = self.client.post(
            "/api/auth/login",
            json={"email": email, "password": "StrongPass123"},
        )
        self.assertEqual(login_response.status_code, 200, login_response.text)
        token = login_response.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def test_movie_endpoints_with_real_tmdb_api(self) -> None:
        headers = self.auth_headers()

        search_response = self.client.get("/api/movies/search", params={"q": "Inception"})
        if search_response.status_code == 502:
            self.skipTest("TMDB API is unreachable from this network")
        self.assertEqual(search_response.status_code, 200, search_response.text)
        search_results = search_response.json()
        self.assertGreater(len(search_results), 0)

        inception = next(
            movie for movie in search_results if movie["tmdb_id"] == 27205
        )
        self.assertEqual(inception["title"], "Inception")
        self.assertEqual(inception["runtime"], 148)

        room_response = self.client.post(
            "/api/rooms",
            json={"name": "API Movie Room", "cover_emoji": "🎬"},
            headers=headers,
        )
        self.assertEqual(room_response.status_code, 201, room_response.text)
        room = room_response.json()
        self.created_room_ids.append(room["id"])

        add_response = self.client.post(
            f"/api/rooms/{room['id']}/movies",
            json={
                "tmdb_id": inception["tmdb_id"],
                "intent_tags": ["mind_bending"],
                "note": "Real TMDB endpoint test",
            },
            headers=headers,
        )
        self.assertEqual(add_response.status_code, 201, add_response.text)
        added_movie = add_response.json()
        self.created_movie_ids.append(added_movie["id"])
        self.assertEqual(added_movie["title"], "Inception")
        self.assertEqual(added_movie["status"], "planned")

        list_response = self.client.get(
            f"/api/rooms/{room['id']}/movies",
            params={"status": "planned"},
            headers=headers,
        )
        self.assertEqual(list_response.status_code, 200, list_response.text)
        self.assertEqual([movie["id"] for movie in list_response.json()], [added_movie["id"]])

        detail_response = self.client.get(
            f"/api/rooms/{room['id']}/movies/{added_movie['id']}",
            headers=headers,
        )
        self.assertEqual(detail_response.status_code, 200, detail_response.text)
        self.assertEqual(detail_response.json()["reviews"], [])

        status_response = self.client.patch(
            f"/api/rooms/{room['id']}/movies/{added_movie['id']}/status",
            json={"status": "watched"},
            headers=headers,
        )
        self.assertEqual(status_response.status_code, 200, status_response.text)
        watched_movie = status_response.json()
        self.assertEqual(watched_movie["status"], "watched")
        self.assertIsNotNone(watched_movie["watched_at"])

        delete_response = self.client.delete(
            f"/api/rooms/{room['id']}/movies/{added_movie['id']}",
            headers=headers,
        )
        self.assertEqual(delete_response.status_code, 200, delete_response.text)
        self.created_movie_ids.remove(added_movie["id"])

    def test_movie_endpoints_with_mocked_tmdb_service(self) -> None:
        headers = self.auth_headers()
        movie_detail = MovieDetail(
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
        search_result = MovieSearchResult(**movie_detail.model_dump())

        with (
            patch(
                "app.routers.movies.tmdb_service.search_movies",
                new=AsyncMock(return_value=[search_result]),
            ),
            patch(
                "app.routers.movies.tmdb_service.get_movie_details",
                new=AsyncMock(return_value=movie_detail),
            ),
        ):
            search_response = self.client.get(
                "/api/movies/search",
                params={"q": "Inception"},
            )
            self.assertEqual(search_response.status_code, 200, search_response.text)
            self.assertEqual(search_response.json()[0]["tmdb_id"], 27205)

            room_response = self.client.post(
                "/api/rooms",
                json={"name": "Mocked API Movie Room", "cover_emoji": "🎬"},
                headers=headers,
            )
            self.assertEqual(room_response.status_code, 201, room_response.text)
            room = room_response.json()
            self.created_room_ids.append(room["id"])

            add_response = self.client.post(
                f"/api/rooms/{room['id']}/movies",
                json={
                    "tmdb_id": 27205,
                    "intent_tags": ["mind_bending"],
                    "note": "Mocked endpoint test",
                },
                headers=headers,
            )
            self.assertEqual(add_response.status_code, 201, add_response.text)
            added_movie = add_response.json()
            self.created_movie_ids.append(added_movie["id"])

            list_response = self.client.get(
                f"/api/rooms/{room['id']}/movies",
                params={"status": "planned"},
                headers=headers,
            )
            self.assertEqual(list_response.status_code, 200, list_response.text)
            response_data = list_response.json()
            # Handle paginated response
            movies = response_data.get("data", response_data) if isinstance(response_data, dict) else response_data
            self.assertEqual(
                [movie["id"] for movie in movies],
                [added_movie["id"]],
            )

            detail_response = self.client.get(
                f"/api/rooms/{room['id']}/movies/{added_movie['id']}",
                headers=headers,
            )
            self.assertEqual(detail_response.status_code, 200, detail_response.text)
            self.assertEqual(detail_response.json()["title"], "Inception")

            status_response = self.client.patch(
                f"/api/rooms/{room['id']}/movies/{added_movie['id']}/status",
                json={"status": "watched"},
                headers=headers,
            )
            self.assertEqual(status_response.status_code, 200, status_response.text)
            self.assertEqual(status_response.json()["status"], "watched")
            self.assertIsNotNone(status_response.json()["watched_at"])

            delete_response = self.client.delete(
                f"/api/rooms/{room['id']}/movies/{added_movie['id']}",
                headers=headers,
            )
            self.assertEqual(delete_response.status_code, 200, delete_response.text)
            self.created_movie_ids.remove(added_movie["id"])


if __name__ == "__main__":
    unittest.main()
