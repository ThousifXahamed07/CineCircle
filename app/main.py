import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import settings
from app.database import close_mongo_connection, connect_to_mongo, get_database
from app.exceptions import CineCircleException, ValidationError
from app.routers import api_router
from app.schemas.response import ErrorResponse, HealthCheckResponse
from app.services import tmdb_service


logger = logging.getLogger(__name__)
limiter = Limiter(key_func=get_remote_address)

# Global startup checks
startup_errors: list[str] = []


async def validate_tmdb_api() -> None:
    """Validate TMDB API key on startup."""
    try:
        # Test TMDB API by fetching configuration
        async with tmdb_service.session as session:
            async with session.get(
                f"https://api.themoviedb.org/3/configuration?api_key={settings.TMDB_API_KEY}"
            ) as response:
                if response.status != 200:
                    logger.warning("❌ TMDB API key validation failed")
                    startup_errors.append(
                        "TMDB API key is invalid or TMDB service is unreachable"
                    )
                else:
                    logger.info("✅ TMDB API key validated successfully")
    except Exception as e:
        logger.warning(f"⚠️ TMDB API validation error: {str(e)}")
        startup_errors.append(f"TMDB validation failed: {str(e)}")


def validate_google_oauth() -> None:
    """Check if Google OAuth is configured."""
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        logger.warning("⚠️ Google OAuth not configured - Google login will be disabled")
    else:
        logger.info("✅ Google OAuth configured")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup and shutdown logic."""
    logger.info("🚀 CineCircle API starting up...")

    # Connect to MongoDB
    await connect_to_mongo()
    db = await get_database()
    logger.info("✅ Connected to MongoDB")

    # Validate TMDB API
    await validate_tmdb_api()

    # Validate Google OAuth
    validate_google_oauth()

    try:
        yield
    finally:
        logger.info("🛑 Shutting down...")
        await close_mongo_connection()
        logger.info("✅ MongoDB connection closed")


app = FastAPI(
    title="CineCircle API",
    description="A collaborative movie-watching social network",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global exception handlers


@app.exception_handler(CineCircleException)
async def cinecircle_exception_handler(
    request: Request, exc: CineCircleException
) -> JSONResponse:
    """Handle CineCircle custom exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            success=False,
            error=exc.message,
            code=exc.code,
        ).model_dump(),
    )


@app.exception_handler(ValidationError)
async def validation_error_handler(
    request: Request, exc: ValidationError
) -> JSONResponse:
    """Handle validation errors."""
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            success=False,
            error=exc.message,
            code=exc.code,
        ).model_dump(),
    )


app.include_router(api_router, prefix="/api")


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {"status": "CineCircle API running"}


@app.get("/health", response_model=HealthCheckResponse)
async def health_check() -> HealthCheckResponse:
    """Health check endpoint."""
    db_status = "connected"
    tmdb_status = "reachable"

    try:
        db = await get_database()
        await db.command("ping")
    except Exception as e:
        logger.error(f"Database health check failed: {str(e)}")
        db_status = "disconnected"

    if startup_errors:
        tmdb_status = "unreachable"

    return HealthCheckResponse(
        status="ok" if db_status == "connected" else "degraded",
        db=db_status,
        tmdb=tmdb_status,
    )

