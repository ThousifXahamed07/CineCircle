import unittest
import uuid
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import HTTPException, status

from app.database import close_mongo_connection, connect_to_mongo, get_database
from app.dependencies.auth import user_to_response
from app.routers.rooms import (
    create_room,
    get_room,
    join_room,
    leave_room,
    list_room_members,
    list_rooms,
)
from app.schemas.room import RoomCreate, RoomInviteJoin


class RoomsFeatureTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        await connect_to_mongo()
        self.db = await get_database()
        self.created_user_ids = []
        self.created_room_ids = []
        self.created_movie_ids = []

        self.creator = await self.create_user("creator")
        self.friend = await self.create_user("friend")
        self.outsider = await self.create_user("outsider")

    async def asyncTearDown(self) -> None:
        for room_id in self.created_room_ids:
            await self.db.rooms.delete_one({"_id": ObjectId(room_id)})

        for movie_id in self.created_movie_ids:
            await self.db.room_movies.delete_one({"_id": movie_id})

        for user_id in self.created_user_ids:
            await self.db.users.delete_one({"_id": user_id})

        await close_mongo_connection()

    async def create_user(self, label: str):
        email = f"rooms-{label}-{uuid.uuid4().hex}@cinecircle.test"
        result = await self.db.users.insert_one(
            {
                "email": email,
                "username": f"rooms_{label}",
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

    async def test_room_lifecycle_membership_and_counts(self) -> None:
        room = await create_room(
            RoomCreate(name="Weekend Watchlist", cover_emoji="🎬"),
            self.creator,
            self.db,
        )
        self.created_room_ids.append(room.id)

        self.assertEqual(room.name, "Weekend Watchlist")
        self.assertEqual(room.cover_emoji, "🎬")
        self.assertEqual(room.created_by, self.creator.id)
        self.assertEqual([member.id for member in room.members], [self.creator.id])
        self.assertEqual(len(room.invite_code), 8)

        creator_doc = await self.db.users.find_one({"email": self.creator.email})
        self.assertIn(room.id, creator_doc["rooms"])

        movie_result = await self.db.room_movies.insert_one(
            {
                "room_id": room.id,
                "tmdb_id": 27205,
                "title": "Inception",
                "poster_url": None,
                "year": 2010,
                "genres": ["Science Fiction"],
                "runtime": 148,
                "overview": "",
                "vote_average": 8.4,
                "added_by": self.creator.id,
                "added_at": datetime.now(timezone.utc),
                "status": "watched",
                "intent_tags": [],
                "note": None,
                "watched_at": datetime.now(timezone.utc),
            }
        )
        self.created_movie_ids.append(movie_result.inserted_id)
        movie_result = await self.db.room_movies.insert_one(
            {
                "room_id": room.id,
                "tmdb_id": 157336,
                "title": "Interstellar",
                "poster_url": None,
                "year": 2014,
                "genres": ["Science Fiction"],
                "runtime": 169,
                "overview": "",
                "vote_average": 8.5,
                "added_by": self.creator.id,
                "added_at": datetime.now(timezone.utc),
                "status": "planned",
                "intent_tags": [],
                "note": None,
                "watched_at": None,
            }
        )
        self.created_movie_ids.append(movie_result.inserted_id)

        creator_rooms = await list_rooms(self.creator, self.db)
        self.assertEqual([listed_room.id for listed_room in creator_rooms], [room.id])
        self.assertEqual(creator_rooms[0].movie_count, 2)
        self.assertEqual(creator_rooms[0].watched_count, 1)

        with self.assertRaises(HTTPException) as forbidden:
            await get_room(room.id, self.outsider, self.db)
        self.assertEqual(forbidden.exception.status_code, status.HTTP_403_FORBIDDEN)

        joined_room = await join_room(
            RoomInviteJoin(invite_code=room.invite_code),
            self.friend,
            self.db,
        )
        self.assertEqual(
            [member.id for member in joined_room.members],
            [self.creator.id, self.friend.id],
        )

        joined_again = await join_room(
            RoomInviteJoin(invite_code=room.invite_code),
            self.friend,
            self.db,
        )
        self.assertEqual(
            [member.id for member in joined_again.members],
            [self.creator.id, self.friend.id],
        )

        friend_doc = await self.db.users.find_one({"email": self.friend.email})
        self.assertEqual(friend_doc["rooms"].count(room.id), 1)

        members = await list_room_members(room.id, self.creator, self.db)
        self.assertEqual([member.id for member in members], [self.creator.id, self.friend.id])

        leave_response = await leave_room(room.id, self.friend, self.db)
        self.assertEqual(leave_response, {"detail": "Left room"})
        room_after_friend_left = await self.db.rooms.find_one({"_id": ObjectId(room.id)})
        self.assertEqual(room_after_friend_left["members"], [self.creator.id])

        friend_doc = await self.db.users.find_one({"email": self.friend.email})
        self.assertNotIn(room.id, friend_doc["rooms"])

        await leave_room(room.id, self.creator, self.db)
        deleted_room = await self.db.rooms.find_one({"_id": ObjectId(room.id)})
        self.assertIsNone(deleted_room)
        self.created_room_ids.remove(room.id)

    async def test_join_missing_invite_code_returns_404(self) -> None:
        with self.assertRaises(HTTPException) as missing:
            await join_room(
                RoomInviteJoin(invite_code="missing1"),
                self.creator,
                self.db,
            )
        self.assertEqual(missing.exception.status_code, status.HTTP_404_NOT_FOUND)


if __name__ == "__main__":
    unittest.main()
