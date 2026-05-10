from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.config import settings
from app.database import get_database
from app.dependencies.auth import get_current_user
from app.schemas.user import GoogleToken, Token, UserCreate, UserLogin, UserResponse
from app.services.auth_service import create_access_token, hash_password, verify_password


router = APIRouter(prefix="/auth", tags=["auth"])


def create_user_token(user: dict) -> Token:
    access_token = create_access_token(
        data={"sub": str(user["_id"]), "email": user["email"]}
    )
    return Token(access_token=access_token)


async def verify_google_id_token(id_token: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": id_token},
        )

    if response.status_code != status.HTTP_200_OK:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google token",
        )

    token_info = response.json()
    if token_info.get("aud") != settings.GOOGLE_CLIENT_ID:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google token audience does not match this application",
        )

    if not token_info.get("sub") or not token_info.get("email"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google token is missing required profile information",
        )

    return token_info


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register(
    user_create: UserCreate,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> Token:
    existing_user = await db.users.find_one({"email": user_create.email})
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    now = datetime.now(timezone.utc)
    user_doc = {
        "email": user_create.email,
        "username": user_create.username,
        "hashed_password": hash_password(user_create.password),
        "avatar_url": user_create.avatar_url,
        "google_id": None,
        "created_at": now,
        "rooms": [],
    }

    try:
        result = await db.users.insert_one(user_doc)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        ) from exc

    user_doc["_id"] = result.inserted_id
    return create_user_token(user_doc)


@router.post("/login", response_model=Token)
async def login(
    credentials: UserLogin,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> Token:
    user = await db.users.find_one({"email": credentials.email})
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    hashed_password = user.get("hashed_password")
    if hashed_password is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This account uses Google sign-in",
        )

    if not verify_password(credentials.password, hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    return create_user_token(user)


@router.get("/me", response_model=UserResponse)
async def me(current_user: UserResponse = Depends(get_current_user)) -> UserResponse:
    return current_user


@router.post("/google", response_model=Token)
async def google_auth(
    google_token: GoogleToken,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> Token:
    token_info = await verify_google_id_token(google_token.token)
    google_id = token_info["sub"]
    email = token_info["email"]
    username = token_info.get("name") or email.split("@", maxsplit=1)[0]
    avatar_url = token_info.get("picture")

    user = await db.users.find_one({"$or": [{"google_id": google_id}, {"email": email}]})
    if user is None:
        user_doc = {
            "email": email,
            "username": username,
            "hashed_password": None,
            "avatar_url": avatar_url,
            "google_id": google_id,
            "created_at": datetime.now(timezone.utc),
            "rooms": [],
        }

        try:
            result = await db.users.insert_one(user_doc)
        except DuplicateKeyError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is already registered",
            ) from exc

        user_doc["_id"] = result.inserted_id
        return create_user_token(user_doc)

    updates: dict[str, Any] = {}
    if not user.get("google_id"):
        updates["google_id"] = google_id
    if avatar_url and not user.get("avatar_url"):
        updates["avatar_url"] = avatar_url

    if updates:
        await db.users.update_one({"_id": user["_id"]}, {"$set": updates})
        user.update(updates)

    return create_user_token(user)
