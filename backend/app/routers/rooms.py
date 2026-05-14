import secrets
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.database import get_database
from app.dependencies.auth import get_current_user, user_to_response
from app.schemas.room import RoomCreate, RoomInviteJoin, RoomResponse
from app.schemas.user import UserResponse


router = APIRouter(prefix="/rooms", tags=["rooms"])


def generate_invite_code() -> str:
    code = "".join(char for char in secrets.token_urlsafe(6) if char.isalnum())
    while len(code) < 8:
        code += "".join(char for char in secrets.token_urlsafe(6) if char.isalnum())
    return code[:8]


async def generate_unique_invite_code(db: AsyncIOMotorDatabase) -> str:
    for _ in range(10):
        invite_code = generate_invite_code()
        existing_room = await db.rooms.find_one({"invite_code": invite_code})
        if existing_room is None:
            return invite_code

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Could not generate a unique invite code",
    )


def parse_room_id(room_id: str) -> ObjectId:
    if not ObjectId.is_valid(room_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found",
        )
    return ObjectId(room_id)


async def get_room_or_404(db: AsyncIOMotorDatabase, room_id: str) -> dict:
    room = await db.rooms.find_one({"_id": parse_room_id(room_id)})
    if room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found",
        )
    return room


def ensure_room_member(room: dict, user_id: str) -> None:
    if user_id not in room.get("members", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this room",
        )


async def get_member_responses(
    db: AsyncIOMotorDatabase,
    member_ids: list[str],
) -> list[UserResponse]:
    object_ids = [ObjectId(member_id) for member_id in member_ids if ObjectId.is_valid(member_id)]
    users = await db.users.find({"_id": {"$in": object_ids}}).to_list(length=None)
    users_by_id = {str(user["_id"]): user for user in users}
    return [
        user_to_response(users_by_id[member_id])
        for member_id in member_ids
        if member_id in users_by_id
    ]


async def get_room_counts(db: AsyncIOMotorDatabase, room_id: str) -> tuple[int, int]:
    movie_count = await db.room_movies.count_documents({"room_id": room_id})
    watched_count = await db.room_movies.count_documents(
        {"room_id": room_id, "status": "watched"}
    )
    return movie_count, watched_count


async def room_to_response(db: AsyncIOMotorDatabase, room: dict) -> RoomResponse:
    room_id = str(room["_id"])
    members = await get_member_responses(db, room.get("members", []))
    movie_count, watched_count = await get_room_counts(db, room_id)

    return RoomResponse(
        id=room_id,
        name=room["name"],
        members=members,
        invite_code=room["invite_code"],
        created_by=room["created_by"],
        created_at=room["created_at"],
        cover_emoji=room.get("cover_emoji"),
        movie_count=movie_count,
        watched_count=watched_count,
    )


@router.post("", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
async def create_room(
    room_create: RoomCreate,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> RoomResponse:
    user_id = current_user.id
    room_doc: dict[str, Any] = {
        "name": room_create.name,
        "created_by": user_id,
        "members": [user_id],
        "invite_code": await generate_unique_invite_code(db),
        "created_at": datetime.now(timezone.utc),
        "cover_emoji": room_create.cover_emoji,
    }

    try:
        result = await db.rooms.insert_one(room_doc)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Invite code already exists",
        ) from exc

    room_doc["_id"] = result.inserted_id
    await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$addToSet": {"rooms": str(result.inserted_id)}},
    )

    return await room_to_response(db, room_doc)


@router.get("", response_model=list[RoomResponse])
async def list_rooms(
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> list[RoomResponse]:
    rooms = await db.rooms.find({"members": current_user.id}).to_list(length=None)
    return [await room_to_response(db, room) for room in rooms]


@router.post("/join", response_model=RoomResponse)
async def join_room(
    invite: RoomInviteJoin,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> RoomResponse:
    room = await db.rooms.find_one({"invite_code": invite.invite_code})
    if room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found",
        )

    room_id = str(room["_id"])
    user_id = current_user.id
    if user_id not in room.get("members", []):
        await db.rooms.update_one(
            {"_id": room["_id"]},
            {"$addToSet": {"members": user_id}},
        )
        await db.users.update_one(
            {"_id": ObjectId(user_id)},
            {"$addToSet": {"rooms": room_id}},
        )
        room = await get_room_or_404(db, room_id)

    return await room_to_response(db, room)


@router.get("/{room_id}", response_model=RoomResponse)
async def get_room(
    room_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> RoomResponse:
    room = await get_room_or_404(db, room_id)
    ensure_room_member(room, current_user.id)
    return await room_to_response(db, room)


@router.delete("/{room_id}/leave")
async def leave_room(
    room_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> dict[str, str]:
    room = await get_room_or_404(db, room_id)
    ensure_room_member(room, current_user.id)

    await db.rooms.update_one(
        {"_id": room["_id"]},
        {"$pull": {"members": current_user.id}},
    )
    await db.users.update_one(
        {"_id": ObjectId(current_user.id)},
        {"$pull": {"rooms": room_id}},
    )

    updated_room = await db.rooms.find_one({"_id": room["_id"]})
    if updated_room is not None and not updated_room.get("members", []):
        await db.rooms.delete_one({"_id": room["_id"]})

    return {"detail": "Left room"}


@router.get("/{room_id}/members", response_model=list[UserResponse])
async def list_room_members(
    room_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> list[UserResponse]:
    room = await get_room_or_404(db, room_id)
    ensure_room_member(room, current_user.id)
    return await get_member_responses(db, room.get("members", []))
