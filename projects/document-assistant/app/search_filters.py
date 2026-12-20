from uuid import UUID

from pydantic import BaseModel, Field


class SearchFilters(BaseModel, extra="forbid"):
    """Explicit search scope shared by the API and every query rewrite."""

    document_ids: list[UUID] | None = Field(default=None, min_length=1)
    page: int | None = Field(default=None, ge=1, le=2147483647, strict=True)
