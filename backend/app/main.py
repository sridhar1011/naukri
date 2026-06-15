"""
Naukri Clone — FastAPI Application Entry Point
================================================
Production-grade setup including:
  - Async lifespan (startup/shutdown hooks for DB and Redis)
  - CORS middleware with environment-aware origins
  - Structured logging (structlog)
  - Global exception handlers
  - Prometheus metrics endpoint
  - Rate limiting (slowapi)
  - OpenAPI documentation with metadata
  - All routers registered with versioned prefix

Architecture:
  Client → CORS → Logging Middleware → Rate Limiter → Router → Service → Repository → DB
"""
import logging
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config.settings import settings
from app.database import (
    connect_to_mongo,
    close_mongo_connection,
    connect_to_redis,
    close_redis_connection,
)
from app.middleware import LoggingMiddleware, register_exception_handlers

# ─────────────────────────────────────────────────────────────────────────────
# Structured Logging Configuration
# ─────────────────────────────────────────────────────────────────────────────
def _configure_logging() -> None:
    """Configure structlog for JSON production logging."""
    log_level = logging.DEBUG if settings.DEBUG else logging.INFO

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            # JSON in production, pretty-print in development
            structlog.processors.JSONRenderer()
            if not settings.DEBUG
            else structlog.dev.ConsoleRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    logging.basicConfig(
        format="%(message)s",
        level=log_level,
    )


_configure_logging()
logger = structlog.get_logger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Rate Limiter
# ─────────────────────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])


# ─────────────────────────────────────────────────────────────────────────────
# Lifespan — Startup & Shutdown
# ─────────────────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manages application startup and shutdown.
    All async resources (DB connections, Redis pools) are initialised here.
    """
    logger.info(
        "Starting Naukri Clone API",
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        debug=settings.DEBUG,
    )

    # ── Startup ──
    await connect_to_mongo()
    await connect_to_redis()

    logger.info("All services connected. Application ready.")

    yield  # ← Application runs here

    # ── Shutdown ──
    logger.info("Shutting down Naukri Clone API...")
    await close_mongo_connection()
    await close_redis_connection()
    logger.info("Shutdown complete.")


# ─────────────────────────────────────────────────────────────────────────────
# FastAPI Application
# ─────────────────────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=settings.APP_DESCRIPTION,
    docs_url="/docs" if settings.DEBUG or settings.ENVIRONMENT != "production" else None,
    redoc_url="/redoc" if settings.DEBUG or settings.ENVIRONMENT != "production" else None,
    openapi_url="/openapi.json",
    lifespan=lifespan,
    contact={
        "name": "Naukri Clone Team",
        "email": "dev@naukri-clone.in",
    },
    license_info={
        "name": "MIT",
    },
)

# ─────────────────────────────────────────────────────────────────────────────
# Rate Limiter Setup
# ─────────────────────────────────────────────────────────────────────────────
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ─────────────────────────────────────────────────────────────────────────────
# Middleware Stack (order matters — outermost executes first on request)
# ─────────────────────────────────────────────────────────────────────────────

# 1. CORS — must be first to handle preflight requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Total-Count"],
)

# 2. Request/Response logging
app.add_middleware(LoggingMiddleware)

# ─────────────────────────────────────────────────────────────────────────────
# Global Exception Handlers
# ─────────────────────────────────────────────────────────────────────────────
register_exception_handlers(app)

# ─────────────────────────────────────────────────────────────────────────────
# Prometheus Metrics
# ─────────────────────────────────────────────────────────────────────────────
Instrumentator(
    should_group_status_codes=True,
    should_ignore_untemplated=True,
    should_respect_env_var=True,
    should_instrument_requests_inprogress=True,
    excluded_handlers=["/health", "/metrics"],
).instrument(app).expose(app, include_in_schema=False, tags=["monitoring"])

# ─────────────────────────────────────────────────────────────────────────────
# Routers
# ─────────────────────────────────────────────────────────────────────────────
API_V1_PREFIX = "/api/v1"

# Import routes lazily to avoid circular imports at module load time
from app.routes.health_routes import router as health_router  # noqa: E402
from app.routes.auth_routes import router as auth_router  # noqa: E402
from app.routes.candidate_routes import router as candidate_router  # noqa: E402
from app.routes.recruiter_routes import router as recruiter_router  # noqa: E402
from app.routes.company_routes import router as company_router  # noqa: E402
from app.routes.job_routes import router as job_router  # noqa: E402
from app.routes.application_routes import router as application_router  # noqa: E402
from app.routes.notification_routes import router as notification_router  # noqa: E402
from app.routes.admin_routes import router as admin_router  # noqa: E402

app.include_router(health_router, tags=["Health"])
app.include_router(auth_router, prefix=API_V1_PREFIX + "/auth", tags=["Authentication"])
app.include_router(candidate_router, prefix=API_V1_PREFIX + "/candidates", tags=["Candidates"])
app.include_router(recruiter_router, prefix=API_V1_PREFIX + "/recruiters", tags=["Recruiters"])
app.include_router(company_router, prefix=API_V1_PREFIX + "/companies", tags=["Companies"])
app.include_router(job_router, prefix=API_V1_PREFIX + "/jobs", tags=["Jobs"])
app.include_router(application_router, prefix=API_V1_PREFIX + "/applications", tags=["Applications"])
app.include_router(notification_router, prefix=API_V1_PREFIX + "/notifications", tags=["Notifications"])
app.include_router(admin_router, prefix=API_V1_PREFIX + "/admin", tags=["Admin"])