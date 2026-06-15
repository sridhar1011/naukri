"""
Application Configuration Settings
====================================
Loads all environment variables via Pydantic BaseSettings.
Provides a single source of truth for all config values across the app.
"""
from functools import lru_cache
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import AnyHttpUrl, field_validator


class Settings(BaseSettings):
    """
    Central configuration class.
    All values are loaded from environment variables or the .env file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ─────────────────────────────────────────────────────
    # Application
    # ─────────────────────────────────────────────────────
    APP_NAME: str = "Naukri Clone API"
    APP_VERSION: str = "1.0.0"
    APP_DESCRIPTION: str = "Production-grade Job Portal API for India"
    DEBUG: bool = False
    ENVIRONMENT: str = "production"  # development | staging | production

    # ─────────────────────────────────────────────────────
    # Server
    # ─────────────────────────────────────────────────────
    HOST: str = "0.0.0.0"
    PORT: int = 8080
    WORKERS: int = 4
    LOG_LEVEL: str = "info"

    # ─────────────────────────────────────────────────────
    # Security & JWT
    # ─────────────────────────────────────────────────────
    SECRET_KEY: str = "CHANGE_ME_USE_OPENSSL_RAND_HEX_32"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    OTP_EXPIRE_MINUTES: int = 10
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 30

    # ─────────────────────────────────────────────────────
    # CORS
    # ─────────────────────────────────────────────────────
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
    ]

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    # ─────────────────────────────────────────────────────
    # MongoDB
    # ─────────────────────────────────────────────────────
    MONGODB_URL: str = "mongodb://localhost:27017/"
    DATABASE_NAME: str = "naukri_db"
    MONGODB_MAX_POOL_SIZE: int = 10
    MONGODB_MIN_POOL_SIZE: int = 1
    MONGODB_SERVER_SELECTION_TIMEOUT_MS: int = 5000

    # ─────────────────────────────────────────────────────
    # Redis
    # ─────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_MAX_CONNECTIONS: int = 20
    CACHE_TTL_SECONDS: int = 300  # 5 minutes default

    # ─────────────────────────────────────────────────────
    # Celery
    # ─────────────────────────────────────────────────────
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # ─────────────────────────────────────────────────────
    # Email (SMTP)
    # ─────────────────────────────────────────────────────
    MAIL_USERNAME: str = ""
    MAIL_PASSWORD: str = ""
    MAIL_FROM: str = "noreply@naukri-clone.in"
    MAIL_FROM_NAME: str = "Naukri Clone"
    MAIL_PORT: int = 587
    MAIL_SERVER: str = "smtp.gmail.com"
    MAIL_TLS: bool = True
    MAIL_SSL: bool = False
    MAIL_USE_CREDENTIALS: bool = True

    # ─────────────────────────────────────────────────────
    # Google Cloud Storage (Resume Uploads)
    # ─────────────────────────────────────────────────────
    GCS_BUCKET_NAME: str = "naukri-clone-resumes"
    GCS_CREDENTIALS_PATH: Optional[str] = None
    GCP_PROJECT_ID: str = "your-gcp-project-id"
    USE_LOCAL_STORAGE: bool = True  # True = local disk, False = GCS
    LOCAL_UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 5

    # ─────────────────────────────────────────────────────
    # Rate Limiting
    # ─────────────────────────────────────────────────────
    RATE_LIMIT_PER_MINUTE: int = 60
    RATE_LIMIT_AUTH_PER_MINUTE: int = 10  # stricter for auth endpoints

    # ─────────────────────────────────────────────────────
    # Pagination
    # ─────────────────────────────────────────────────────
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100

    # ─────────────────────────────────────────────────────
    # Frontend URL (for email links)
    # ─────────────────────────────────────────────────────
    FRONTEND_URL: str = "http://localhost:3000"

    # ─────────────────────────────────────────────────────
    # Admin
    # ─────────────────────────────────────────────────────
    ADMIN_EMAIL: str = "admin@naukri-clone.in"
    ADMIN_PASSWORD: str = "CHANGE_ME_STRONG_ADMIN_PASSWORD"


@lru_cache()
def get_settings() -> Settings:
    """
    Returns a cached singleton Settings instance.
    Use this as a FastAPI dependency: Depends(get_settings)
    """
    return Settings()


# Module-level singleton for non-DI usage
settings = get_settings()
