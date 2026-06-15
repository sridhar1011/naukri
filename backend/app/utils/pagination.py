"""
Pagination Utilities
=====================
Provides offset-based pagination helpers for MongoDB queries.
"""
from typing import Any, List
from fastapi import Query
from motor.motor_asyncio import AsyncIOMotorCollection
from app.config.settings import settings


class PaginationParams:
    """
    FastAPI dependency for extracting pagination parameters from query strings.

    Usage:
        @router.get("/jobs")
        async def list_jobs(pagination: PaginationParams = Depends()):
            skip = pagination.skip
            limit = pagination.limit
    """

    def __init__(
        self,
        page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
        page_size: int = Query(
            default=settings.DEFAULT_PAGE_SIZE,
            ge=1,
            le=settings.MAX_PAGE_SIZE,
            description="Number of items per page",
        ),
    ):
        self.page = page
        self.page_size = page_size
        self.skip = (page - 1) * page_size
        self.limit = page_size


async def paginate_query(
    collection: AsyncIOMotorCollection,
    query_filter: dict,
    pagination: PaginationParams,
    sort_field: str = "created_at",
    sort_direction: int = -1,
    projection: dict | None = None,
) -> tuple[List[Any], int]:
    """
    Execute a paginated MongoDB query.

    Returns:
        Tuple of (list of documents, total count)
    """
    # Get total count for pagination metadata
    total = await collection.count_documents(query_filter)

    # Fetch paginated results
    cursor = collection.find(query_filter, projection)
    cursor = cursor.sort(sort_field, sort_direction)
    cursor = cursor.skip(pagination.skip).limit(pagination.limit)

    documents = await cursor.to_list(length=pagination.limit)
    return documents, total
