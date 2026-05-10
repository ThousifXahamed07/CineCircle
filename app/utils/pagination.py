"""Pagination utilities."""

from typing import TypeVar, Generic, Any

from pydantic import BaseModel

T = TypeVar("T")


class PaginationParams(BaseModel):
    """Pagination parameters."""

    page: int = 1
    limit: int = 20

    def __init__(self, page: int = 1, limit: int = 20):
        super().__init__(page=page, limit=limit)
        if self.page < 1:
            self.page = 1
        if self.limit < 1:
            self.limit = 1
        if self.limit > 100:
            self.limit = 100

    @property
    def skip(self) -> int:
        """Calculate skip value for MongoDB."""
        return (self.page - 1) * self.limit


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated response."""

    data: list[Any]
    total: int
    page: int
    limit: int

    @property
    def pages(self) -> int:
        """Calculate total pages."""
        return (self.total + self.limit - 1) // self.limit
