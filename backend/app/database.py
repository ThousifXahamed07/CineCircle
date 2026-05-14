from typing import Optional

import certifi

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.config import settings


client: Optional[AsyncIOMotorClient] = None
database: Optional[AsyncIOMotorDatabase] = None


async def connect_to_mongo() -> None:
    global client, database

    client = AsyncIOMotorClient(
        settings.MONGODB_URL,
        tlsCAFile=certifi.where(),
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=10000,
        socketTimeoutMS=10000,
    )
    database = client[settings.DB_NAME]
    await create_indexes()


async def close_mongo_connection() -> None:
    global client, database

    if client is not None:
        client.close()

    client = None
    database = None


async def create_indexes() -> None:
    db = await get_database()
    
    # Users collection indexes
    await db.users.create_index("email", unique=True)
    await db.users.create_index("google_id", sparse=True)
    
    # Rooms collection indexes
    await db.rooms.create_index("invite_code", unique=True)
    await db.rooms.create_index("members")
    await db.rooms.create_index("created_by")
    
    # Room movies collection indexes
    await db.room_movies.create_index([("room_id", 1), ("tmdb_id", 1)], unique=True)
    await db.room_movies.create_index([("room_id", 1), ("status", 1)])
    await db.room_movies.create_index("added_by")
    
    # Reviews collection indexes
    await db.reviews.create_index(
        [("room_id", 1), ("tmdb_id", 1), ("user_id", 1)], unique=True
    )
    await db.reviews.create_index([("room_movie_id", 1), ("user_id", 1)], unique=True)
    await db.reviews.create_index([("room_id", 1), ("tmdb_id", 1)])
    await db.reviews.create_index("user_id")
    await db.reviews.create_index("created_at")


async def get_database() -> AsyncIOMotorDatabase:
    if database is None:
        raise RuntimeError("Database is not connected")

    return database
