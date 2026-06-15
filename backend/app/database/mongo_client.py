"""
MongoDB Async Client
=====================
Uses Motor (async MongoDB driver) for all database operations.
Provides a database dependency for FastAPI route injection and
a module-level client for lifespan management.

Request Flow:
  FastAPI Route → Depends(get_database) → AsyncIOMotorDatabase → Collection
"""
import structlog
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import IndexModel, ASCENDING, DESCENDING, TEXT
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
from app.config.settings import settings

logger = structlog.get_logger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Module-Level Client (managed via FastAPI lifespan)
# ─────────────────────────────────────────────────────────────────────────────
_client: AsyncIOMotorClient | None = None
_database: AsyncIOMotorDatabase | None = None


async def connect_to_mongo() -> None:
    """
    Opens the Motor connection pool.
    Called once during FastAPI application startup via lifespan.
    """
    global _client, _database

    logger.info("Connecting to MongoDB...", url=settings.MONGODB_URL[:30] + "***")
    try:
        _client = AsyncIOMotorClient(
            settings.MONGODB_URL,
            maxPoolSize=settings.MONGODB_MAX_POOL_SIZE,
            minPoolSize=settings.MONGODB_MIN_POOL_SIZE,
            serverSelectionTimeoutMS=settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
            appname=settings.APP_NAME,
        )

        # Verify connection
        await _client.admin.command("ping")
        _database = _client[settings.DATABASE_NAME]

        logger.info(
            "MongoDB connected successfully",
            database=settings.DATABASE_NAME,
        )

        # Ensure indexes on startup
        await _create_indexes(_database)

    except (ConnectionFailure, ServerSelectionTimeoutError) as e:
        logger.error("Failed to connect to MongoDB", error=str(e))
        raise


async def close_mongo_connection() -> None:
    """
    Closes the Motor connection pool.
    Called once during FastAPI application shutdown via lifespan.
    """
    global _client, _database
    if _client:
        _client.close()
        _client = None
        _database = None
        logger.info("MongoDB connection closed")


def get_database() -> AsyncIOMotorDatabase:
    """
    FastAPI dependency — injects the database instance.

    Usage:
        async def my_route(db: AsyncIOMotorDatabase = Depends(get_database)):
            ...
    """
    if _database is None:
        raise RuntimeError(
            "Database not initialised. "
            "Ensure connect_to_mongo() is called during app startup."
        )
    return _database


# ─────────────────────────────────────────────────────────────────────────────
# Index Management
# ─────────────────────────────────────────────────────────────────────────────
async def _create_indexes(db: AsyncIOMotorDatabase) -> None:
    """
    Creates all required MongoDB indexes on application startup.
    Uses ensure_index semantics — safe to call on every startup.
    """
    logger.info("Creating MongoDB indexes...")

    # Users collection
    await db.users.create_indexes([
        IndexModel([("email", ASCENDING)], unique=True, name="users_email_unique"),
        IndexModel([("phone", ASCENDING)], sparse=True, name="users_phone_sparse"),
        IndexModel([("role", ASCENDING)], name="users_role"),
        IndexModel([("created_at", DESCENDING)], name="users_created_at"),
    ])

    # Candidates collection
    await db.candidates.create_indexes([
        IndexModel([("user_id", ASCENDING)], unique=True, name="candidates_user_id"),
        IndexModel([("skills", ASCENDING)], name="candidates_skills"),
        IndexModel([("location.city", ASCENDING)], name="candidates_city"),
        IndexModel([("profile_completion", DESCENDING)], name="candidates_completion"),
    ])

    # Companies collection
    await db.companies.create_indexes([
        IndexModel([("slug", ASCENDING)], unique=True, name="companies_slug_unique"),
        IndexModel([("recruiter_id", ASCENDING)], name="companies_recruiter"),
        IndexModel([("is_verified", ASCENDING)], name="companies_verified"),
        IndexModel([("name", TEXT)], name="companies_text_search"),
    ])

    # Jobs collection
    await db.jobs.create_indexes([
        IndexModel([("company_id", ASCENDING)], name="jobs_company"),
        IndexModel([("recruiter_id", ASCENDING)], name="jobs_recruiter"),
        IndexModel([("status", ASCENDING)], name="jobs_status"),
        IndexModel([("location.city", ASCENDING)], name="jobs_city"),
        IndexModel([("skills_required", ASCENDING)], name="jobs_skills"),
        IndexModel([("salary_min", ASCENDING), ("salary_max", DESCENDING)], name="jobs_salary"),
        IndexModel([("created_at", DESCENDING)], name="jobs_created_at"),
        IndexModel(
            [("title", TEXT), ("description", TEXT), ("skills_required", TEXT)],
            name="jobs_text_search",
        ),
    ])

    # Applications collection
    await db.applications.create_indexes([
        IndexModel(
            [("candidate_id", ASCENDING), ("job_id", ASCENDING)],
            unique=True,
            name="applications_unique_apply",
        ),
        IndexModel([("job_id", ASCENDING)], name="applications_job"),
        IndexModel([("candidate_id", ASCENDING)], name="applications_candidate"),
        IndexModel([("status", ASCENDING)], name="applications_status"),
        IndexModel([("applied_at", DESCENDING)], name="applications_applied_at"),
    ])

    # Notifications collection
    await db.notifications.create_indexes([
        IndexModel([("user_id", ASCENDING)], name="notifications_user"),
        IndexModel([("is_read", ASCENDING)], name="notifications_read"),
        IndexModel([("created_at", DESCENDING)], name="notifications_created_at"),
        IndexModel(
            [("created_at", ASCENDING)],
            expireAfterSeconds=30 * 24 * 3600,  # TTL: 30 days
            name="notifications_ttl",
        ),
    ])

    # OTP collection (TTL index — auto-expires)
    await db.otps.create_indexes([
        IndexModel([("email", ASCENDING)], name="otps_email"),
        IndexModel(
            [("created_at", ASCENDING)],
            expireAfterSeconds=settings.OTP_EXPIRE_MINUTES * 60,
            name="otps_ttl",
        ),
    ])

    # Saved Jobs collection
    await db.saved_jobs.create_indexes([
        IndexModel(
            [("candidate_id", ASCENDING), ("job_id", ASCENDING)],
            unique=True,
            name="saved_jobs_unique",
        ),
        IndexModel([("candidate_id", ASCENDING)], name="saved_jobs_candidate"),
    ])

    logger.info("MongoDB indexes created successfully")
