"""
FastAPI JWT Authentication Dependency
=======================================
Provides reusable dependencies for protecting routes:
  - get_current_user: validates JWT, returns user dict
  - require_candidate: asserts role = candidate
  - require_recruiter: asserts role = recruiter
  - require_admin: asserts role = admin
  - optional_user: returns user if token present, else None

Request Flow:
  Route → Depends(get_current_user) → Bearer Token → JWT decode
        → Redis blacklist check → UserRepository → user dict
"""
from typing import Optional

import structlog
import redis.asyncio as aioredis
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.database import get_database, get_redis
from app.database.redis_client import RedisCache, blacklist_token_key
from app.repositories.user_repository import UserRepository
from app.utils.security import decode_token

logger = structlog.get_logger(__name__)

# Bearer token extractor
bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncIOMotorDatabase = Depends(get_database),
    redis: aioredis.Redis = Depends(get_redis),
) -> dict:
    """
    Validate Bearer JWT and return the authenticated user dict.

    Raises:
        401 if token is missing, invalid, expired, or blacklisted
        401 if user no longer exists
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials

    try:
        payload = decode_token(token)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Check token type
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type.",
        )

    # Check blacklist (logout / password change)
    jti = payload.get("jti")
    if jti:
        cache = RedisCache(redis)
        if await cache.exists(blacklist_token_key(jti)):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has been revoked. Please log in again.",
            )

    # Load user from DB
    user_id = payload.get("sub")
    user_repo = UserRepository(db)
    user = await user_repo.find_by_id(user_id, projection={"hashed_password": 0})

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found.",
        )

    if user.get("status") == "suspended":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been suspended.",
        )

    # Attach jti for logout use
    user["_jti"] = jti
    return user


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncIOMotorDatabase = Depends(get_database),
    redis: aioredis.Redis = Depends(get_redis),
) -> Optional[dict]:
    """
    Optional authentication — returns user if valid token present, else None.
    Used for routes that work both anonymously and authenticated.
    """
    if not credentials:
        return None
    try:
        return await get_current_user(credentials, db, redis)
    except HTTPException:
        return None


def require_role(*roles: str):
    """
    Factory for role-based access control dependencies.

    Usage:
        @router.get("/admin/users")
        async def admin_list(user=Depends(require_role("admin"))):
            ...
    """
    async def role_checker(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user.get("role") not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required role(s): {', '.join(roles)}.",
            )
        return current_user
    return role_checker


# Convenience role-specific dependencies
require_candidate = require_role("candidate")
require_recruiter = require_role("recruiter")
require_admin = require_role("admin")
require_recruiter_or_admin = require_role("recruiter", "admin")
