"""Response wrapper schemas for consistent API responses."""

from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class PaginationMeta(BaseModel):
    """Pagination metadata."""

    total: int
    page: int
    limit: int
    pages: int


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated response wrapper."""

    data: list[Any]
    pagination: PaginationMeta
    success: bool = True


class SuccessResponse(BaseModel, Generic[T]):
    """Success response wrapper."""

    success: bool = True
    data: Any


class ErrorResponse(BaseModel):
    """Error response wrapper."""

    success: bool = False
    error: str
    code: str


class HealthCheckResponse(BaseModel):
    """Health check response."""

    status: str
    db: str
    tmdb: str
