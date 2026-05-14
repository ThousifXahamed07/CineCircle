from fastapi import APIRouter

from app.routers.auth import router as auth_router
from app.routers.movies import router as movies_router
from app.routers.rooms import router as rooms_router
from app.routers.insights import router as insights_router


api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(rooms_router)
api_router.include_router(movies_router)
api_router.include_router(insights_router)
