"""
Base Repository
================
Generic async MongoDB CRUD repository.
All domain repositories inherit from this base.

Pattern:
  Route → Service → Repository → Motor (MongoDB)

The repository layer is responsible ONLY for data access.
No business logic lives here.
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from bson import ObjectId
from bson.errors import InvalidId
from motor.motor_asyncio import AsyncIOMotorCollection, AsyncIOMotorDatabase
import structlog

logger = structlog.get_logger(__name__)


def to_object_id(id_str: str) -> ObjectId:
    """
    Convert a string to a MongoDB ObjectId.

    Raises:
        ValueError: If the string is not a valid ObjectId
    """
    try:
        return ObjectId(id_str)
    except (InvalidId, TypeError):
        raise ValueError(f"'{id_str}' is not a valid resource ID.")


class BaseRepository:
    """
    Generic async CRUD repository for a single MongoDB collection.

    Usage:
        class UserRepository(BaseRepository):
            def __init__(self, db):
                super().__init__(db, "users")
    """

    def __init__(self, db: AsyncIOMotorDatabase, collection_name: str):
        self._db = db
        self._collection: AsyncIOMotorCollection = db[collection_name]
        self._collection_name = collection_name

    # ─────────────────────────────────────────────────────
    # Create
    # ─────────────────────────────────────────────────────

    async def create(self, document: dict) -> str:
        """Insert a new document. Returns the inserted _id as string."""
        result = await self._collection.insert_one(document)
        return str(result.inserted_id)

    # ─────────────────────────────────────────────────────
    # Read
    # ─────────────────────────────────────────────────────

    async def find_by_id(self, id_str: str, projection: dict | None = None) -> Optional[dict]:
        """Find a document by its ObjectId string."""
        oid = to_object_id(id_str)
        return await self._collection.find_one({"_id": oid}, projection)

    async def find_one(self, filter_dict: dict, projection: dict | None = None) -> Optional[dict]:
        """Find the first document matching the filter."""
        return await self._collection.find_one(filter_dict, projection)

    async def find_many(
        self,
        filter_dict: dict,
        skip: int = 0,
        limit: int = 20,
        sort_field: str = "created_at",
        sort_direction: int = -1,
        projection: dict | None = None,
    ) -> Tuple[List[dict], int]:
        """
        Find multiple documents with pagination.

        Returns:
            Tuple of (list of documents, total count)
        """
        total = await self._collection.count_documents(filter_dict)

        cursor = self._collection.find(filter_dict, projection)
        cursor = cursor.sort(sort_field, sort_direction)
        cursor = cursor.skip(skip).limit(limit)

        documents = await cursor.to_list(length=limit)
        return documents, total

    async def exists(self, filter_dict: dict) -> bool:
        """Check if a document matching the filter exists."""
        count = await self._collection.count_documents(filter_dict, limit=1)
        return count > 0

    async def count(self, filter_dict: dict) -> int:
        """Count documents matching the filter."""
        return await self._collection.count_documents(filter_dict)

    # ─────────────────────────────────────────────────────
    # Update
    # ─────────────────────────────────────────────────────

    async def update_by_id(self, id_str: str, update_dict: dict) -> bool:
        """
        Update a document by ObjectId.
        Automatically sets updated_at timestamp.

        Returns:
            True if a document was modified, False otherwise
        """
        oid = to_object_id(id_str)
        update_dict["updated_at"] = datetime.now(timezone.utc)

        result = await self._collection.update_one(
            {"_id": oid},
            {"$set": update_dict},
        )
        return result.modified_count > 0

    async def update_one(self, filter_dict: dict, update_dict: dict, upsert: bool = False) -> bool:
        """Update first document matching filter."""
        if "$set" not in update_dict:
            update_dict = {"$set": update_dict}

        # Auto-inject updated_at into $set
        if "$set" in update_dict:
            update_dict["$set"]["updated_at"] = datetime.now(timezone.utc)

        result = await self._collection.update_one(
            filter_dict, update_dict, upsert=upsert
        )
        return result.modified_count > 0 or result.upserted_id is not None

    async def push_to_array(self, id_str: str, field: str, value: Any) -> bool:
        """Push a value to an array field in a document."""
        oid = to_object_id(id_str)
        result = await self._collection.update_one(
            {"_id": oid},
            {
                "$push": {field: value},
                "$set": {"updated_at": datetime.now(timezone.utc)},
            },
        )
        return result.modified_count > 0

    async def pull_from_array(self, id_str: str, field: str, match: dict) -> bool:
        """Pull (remove) matching elements from an array field."""
        oid = to_object_id(id_str)
        result = await self._collection.update_one(
            {"_id": oid},
            {
                "$pull": {field: match},
                "$set": {"updated_at": datetime.now(timezone.utc)},
            },
        )
        return result.modified_count > 0

    async def increment_field(self, id_str: str, field: str, amount: int = 1) -> bool:
        """Atomically increment a numeric field."""
        oid = to_object_id(id_str)
        result = await self._collection.update_one(
            {"_id": oid},
            {
                "$inc": {field: amount},
                "$set": {"updated_at": datetime.now(timezone.utc)},
            },
        )
        return result.modified_count > 0

    # ─────────────────────────────────────────────────────
    # Delete
    # ─────────────────────────────────────────────────────

    async def delete_by_id(self, id_str: str) -> bool:
        """Delete a document by ObjectId. Returns True if deleted."""
        oid = to_object_id(id_str)
        result = await self._collection.delete_one({"_id": oid})
        return result.deleted_count > 0

    async def delete_one(self, filter_dict: dict) -> bool:
        """Delete first document matching filter."""
        result = await self._collection.delete_one(filter_dict)
        return result.deleted_count > 0

    # ─────────────────────────────────────────────────────
    # Aggregation
    # ─────────────────────────────────────────────────────

    async def aggregate(self, pipeline: List[dict]) -> List[dict]:
        """Execute a MongoDB aggregation pipeline."""
        cursor = self._collection.aggregate(pipeline)
        return await cursor.to_list(length=None)
