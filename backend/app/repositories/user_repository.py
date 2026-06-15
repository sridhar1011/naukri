"""
User Repository
================
Data access layer for the users collection.
Extends BaseRepository with user-specific queries.
"""
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.repositories.base_repository import BaseRepository


class UserRepository(BaseRepository):
    """Repository for the users collection."""

    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db, "users")

    async def find_by_email(self, email: str) -> Optional[dict]:
        """Find a user by email address (case-insensitive)."""
        return await self.find_one({"email": email.lower().strip()})

    async def find_by_phone(self, phone: str) -> Optional[dict]:
        """Find a user by phone number."""
        return await self.find_one({"phone": phone})

    async def email_exists(self, email: str) -> bool:
        """Check if an email is already registered."""
        return await self.exists({"email": email.lower().strip()})

    async def verify_email(self, user_id: str) -> bool:
        """Mark user's email as verified."""
        return await self.update_by_id(
            user_id,
            {"is_email_verified": True, "status": "active"},
        )

    async def update_last_login(self, user_id: str) -> bool:
        """Update last login timestamp and increment login counter."""
        from datetime import datetime, timezone
        return await self.update_one(
            {"_id": self._to_oid(user_id)},
            {
                "$set": {"last_login_at": datetime.now(timezone.utc)},
                "$inc": {"login_count": 1},
            },
        )

    async def record_failed_login(self, user_id: str) -> int:
        """Increment failed login attempts counter. Returns new count."""
        from bson import ObjectId
        result = await self._collection.find_one_and_update(
            {"_id": ObjectId(user_id)},
            {"$inc": {"failed_login_attempts": 1}},
            return_document=True,
        )
        return result.get("failed_login_attempts", 0) if result else 0

    async def reset_failed_login(self, user_id: str) -> bool:
        """Reset failed login attempts after successful login."""
        return await self.update_by_id(
            user_id,
            {"failed_login_attempts": 0, "lockout_until": None},
        )

    async def update_password(self, user_id: str, hashed_password: str) -> bool:
        """Update user's hashed password."""
        return await self.update_by_id(user_id, {"hashed_password": hashed_password})

    async def update_profile_picture(self, user_id: str, url: str) -> bool:
        """Update user's profile picture URL."""
        return await self.update_by_id(user_id, {"profile_picture_url": url})

    async def get_users_paginated(
        self,
        role: str | None = None,
        status: str | None = None,
        skip: int = 0,
        limit: int = 20,
    ):
        """Admin: list users with optional role/status filter."""
        filter_dict = {}
        if role:
            filter_dict["role"] = role
        if status:
            filter_dict["status"] = status

        # Don't return password hashes to admin
        projection = {"hashed_password": 0}
        return await self.find_many(
            filter_dict, skip=skip, limit=limit, projection=projection
        )

    def _to_oid(self, id_str: str):
        from bson import ObjectId
        return ObjectId(id_str)
