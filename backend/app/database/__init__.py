"""Database package — exports all connection helpers."""
from app.database.mongo_client import (
    connect_to_mongo,
    close_mongo_connection,
    get_database,
)
from app.database.redis_client import (
    connect_to_redis,
    close_redis_connection,
    get_redis,
    RedisCache,
)

__all__ = [
    "connect_to_mongo",
    "close_mongo_connection",
    "get_database",
    "connect_to_redis",
    "close_redis_connection",
    "get_redis",
    "RedisCache",
]
