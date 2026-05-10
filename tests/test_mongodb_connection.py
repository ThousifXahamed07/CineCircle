import unittest
import uuid
from datetime import datetime, timezone

from app.database import close_mongo_connection, connect_to_mongo, get_database


class MongoDBConnectionTest(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self) -> None:
        await close_mongo_connection()

    async def test_atlas_connection_indexes_and_crud(self) -> None:
        await connect_to_mongo()
        db = await get_database()

        ping = await db.command("ping")
        self.assertEqual(ping.get("ok"), 1.0)

        email = f"codex-smoke-{uuid.uuid4().hex}@cinecircle.test"
        result = await db.users.insert_one(
            {
                "email": email,
                "username": "codex_smoke",
                "hashed_password": "test_hash",
                "avatar_url": None,
                "google_id": None,
                "created_at": datetime.now(timezone.utc),
                "rooms": [],
            }
        )

        try:
            found = await db.users.find_one({"_id": result.inserted_id})
            self.assertIsNotNone(found)
            self.assertEqual(found["email"], email)

            await db.users.update_one(
                {"_id": result.inserted_id},
                {"$push": {"rooms": "smoke-room"}},
            )
            updated = await db.users.find_one({"_id": result.inserted_id})
            self.assertIsNotNone(updated)
            self.assertIn("smoke-room", updated["rooms"])

            users_indexes = await db.users.index_information()
            rooms_indexes = await db.rooms.index_information()
            self.assertIn("email_1", users_indexes)
            self.assertIn("members_1", rooms_indexes)
        finally:
            await db.users.delete_one({"_id": result.inserted_id})


if __name__ == "__main__":
    unittest.main()
