"""
Standard API Response Envelope
================================
All API responses follow the same structure:

Success:
  {
    "success": true,
    "data": { ... },
    "message": "Operation successful",
    "errors": [],
    "meta": { "page": 1, "total": 100, ... }  // optional, for paginated lists
  }

Error:
  {
    "success": false,
    "data": null,
    "message": "Human-readable error description",
    "errors": [ { "field": "email", "message": "...", "type": "..." } ],
    "request_id": "uuid"
  }
"""
from typing import Any, Generic, List, Optional, TypeVar
from pydantic import BaseModel

T = TypeVar("T")


class PaginationMeta(BaseModel):
    """Metadata for paginated list responses."""
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_next: bool
    has_previous: bool


class ApiResponse(BaseModel, Generic[T]):
    """
    Generic API response envelope.
    Used as the return type for all route handlers.
    """
    success: bool = True
    data: Optional[T] = None
    message: str = "Success"
    errors: List[Any] = []
    meta: Optional[PaginationMeta] = None


# ─────────────────────────────────────────────────────────────────────────────
# Response Builder Functions
# ─────────────────────────────────────────────────────────────────────────────

def success_response(
    data: Any = None,
    message: str = "Success",
    meta: Optional[PaginationMeta] = None,
) -> dict:
    """Build a successful API response dict."""
    return {
        "success": True,
        "data": data,
        "message": message,
        "errors": [],
        "meta": meta.model_dump() if meta else None,
    }


def error_response(
    message: str = "An error occurred",
    errors: Optional[List[dict]] = None,
    data: Any = None,
) -> dict:
    """Build an error API response dict."""
    return {
        "success": False,
        "data": data,
        "message": message,
        "errors": errors or [],
        "meta": None,
    }


def paginate(
    data: list,
    page: int,
    page_size: int,
    total_items: int,
) -> dict:
    """Build a paginated success response dict."""
    total_pages = (total_items + page_size - 1) // page_size if page_size > 0 else 0
    meta = PaginationMeta(
        page=page,
        page_size=page_size,
        total_items=total_items,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_previous=page > 1,
    )
    return success_response(data=data, message="Data retrieved successfully", meta=meta)
