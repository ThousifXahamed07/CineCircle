import asyncio
import types
from typing import Optional

import certifi


# Motor 2.x is the compatible async driver line for PyMongo 3.12, but it still
# imports asyncio.coroutine, which Python 3.14 removed.
if not hasattr(asyncio, "coroutine"):
    asyncio.coroutine = types.coroutine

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
    await db.users.create_index("email", unique=True)
    await db.rooms.create_index("members")


async def get_database() -> AsyncIOMotorDatabase:
    if database is None:
        raise RuntimeError("Database is not connected")

    return database
