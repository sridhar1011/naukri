"""
Auth Service
=============
Handles all authentication business logic:
  - User registration with OTP verification
  - Login with JWT issuance
  - Token refresh
  - OTP generation/verification
  - Forgot password / reset password
  - Change password
  - Logout (token blacklisting)

Request Flow:
  AuthRoute → AuthService → UserRepository + RedisCache
                          → Celery (email tasks)
"""
from datetime import datetime, timezone, timedelta
from typing import Tuple

import structlog
import redis.asyncio as aioredis
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config.settings import settings
from app.database.redis_client import (
    RedisCache,
    otp_key,
    refresh_token_key,
    blacklist_token_key,
)
from app.models.user import UserRole, UserStatus, new_user_document, serialize_user
from app.models.candidate import new_candidate_document
from app.models.domain_models import new_recruiter_document
from app.repositories.user_repository import UserRepository
from app.repositories.domain_repositories import CandidateRepository, RecruiterRepository
from app.schemas.auth_schema import (
    RegisterRequest, LoginRequest, TokenResponse,
    AuthResponse, UserResponse,
)
from app.utils.security import (
    hash_password, verify_password,
    create_access_token, create_refresh_token, decode_token,
    create_password_reset_token, decode_password_reset_token,
    generate_otp,
)

logger = structlog.get_logger(__name__)


class AuthService:
    """
    Authentication service — orchestrates user registration, login,
    token management, OTP flows, and password operations.
    """

    def __init__(
        self,
        db: AsyncIOMotorDatabase,
        redis: aioredis.Redis,
    ):
        self._user_repo = UserRepository(db)
        self._candidate_repo = CandidateRepository(db)
        self._recruiter_repo = RecruiterRepository(db)
        self._cache = RedisCache(redis)

    # ─────────────────────────────────────────────────────
    # Registration
    # ─────────────────────────────────────────────────────

    async def register(self, data: RegisterRequest) -> dict:
        """
        Register a new user:
          1. Check email uniqueness
          2. Hash password
          3. Insert user document
          4. Create linked profile (candidate / recruiter)
          5. Generate & cache OTP
          6. Trigger welcome + OTP email (Celery task)
          7. Return user data (email not yet verified)
        """
        logger.info("Registering new user", email=data.email, role=data.role)

        # 1. Check uniqueness
        if await self._user_repo.email_exists(data.email):
            raise ValueError("An account with this email already exists.")

        # 2. Hash password
        hashed = hash_password(data.password)

        # 3. Insert user
        user_doc = new_user_document(
            email=data.email,
            hashed_password=hashed,
            full_name=data.full_name,
            role=data.role,
            phone=data.phone,
        )
        user_id = await self._user_repo.create(user_doc)

        # 4. Create linked profile
        if data.role == UserRole.CANDIDATE:
            candidate_doc = new_candidate_document(user_id)
            await self._candidate_repo.create(candidate_doc)
        elif data.role == UserRole.RECRUITER:
            recruiter_doc = new_recruiter_document(user_id)
            await self._recruiter_repo.create(recruiter_doc)

        # 5. Generate OTP and cache in Redis
        otp = generate_otp()
        await self._cache.set(
            otp_key(data.email),
            otp,
            ttl=settings.OTP_EXPIRE_MINUTES * 60,
        )

        # 6. Trigger email (import here to avoid circular dep)
        try:
            from app.tasks.email_tasks import send_otp_email
            send_otp_email.delay(data.email, data.full_name, otp)
        except Exception as e:
            logger.warning("Failed to queue OTP email", error=str(e))

        logger.info("User registered successfully", user_id=user_id, email=data.email)

        # 7. Return safe user data
        created_user = await self._user_repo.find_by_id(user_id)
        return serialize_user(created_user)

    # ─────────────────────────────────────────────────────
    # OTP Verification
    # ─────────────────────────────────────────────────────

    async def verify_otp(self, email: str, otp: str) -> bool:
        """
        Verify OTP and activate user account.
        """
        cached_otp = await self._cache.get(otp_key(email))
        if not cached_otp:
            raise ValueError("OTP has expired. Please request a new one.")
        if str(cached_otp) != str(otp):
            raise ValueError("Invalid OTP. Please check and try again.")

        # Find user and mark email verified
        user = await self._user_repo.find_by_email(email)
        if not user:
            raise FileNotFoundError("User not found.")

        await self._user_repo.verify_email(str(user["_id"]))
        await self._cache.delete(otp_key(email))

        logger.info("Email verified", email=email)
        return True

    async def resend_otp(self, email: str) -> None:
        """Resend OTP email."""
        user = await self._user_repo.find_by_email(email)
        if not user:
            raise FileNotFoundError("No account found with this email.")
        if user.get("is_email_verified"):
            raise ValueError("This email is already verified.")

        otp = generate_otp()
        await self._cache.set(
            otp_key(email),
            otp,
            ttl=settings.OTP_EXPIRE_MINUTES * 60,
        )

        try:
            from app.tasks.email_tasks import send_otp_email
            send_otp_email.delay(email, user["full_name"], otp)
        except Exception as e:
            logger.warning("Failed to queue OTP email", error=str(e))

    # ─────────────────────────────────────────────────────
    # Login
    # ─────────────────────────────────────────────────────

    async def login(self, data: LoginRequest) -> AuthResponse:
        """
        Authenticate user and return tokens.
          1. Find user by email
          2. Check account status
          3. Verify password
          4. Issue access + refresh tokens
          5. Store refresh token in Redis
          6. Update last login
        """
        user = await self._user_repo.find_by_email(data.email)

        # Generic error message to avoid email enumeration
        invalid_creds_msg = "Invalid email or password."

        if not user:
            raise ValueError(invalid_creds_msg)

        user_id = str(user["_id"])

        # Check lockout
        lockout_until = user.get("lockout_until")
        if lockout_until and lockout_until > datetime.now(timezone.utc):
            remaining = int((lockout_until - datetime.now(timezone.utc)).total_seconds() / 60)
            raise ValueError(f"Account is temporarily locked. Try again in {remaining} minutes.")

        # Check account status
        if user.get("status") == UserStatus.SUSPENDED.value:
            raise PermissionError("Your account has been suspended. Contact support.")

        if user.get("status") == UserStatus.PENDING_VERIFICATION.value:
            raise ValueError("Please verify your email address before logging in.")

        # Verify password
        if not verify_password(data.password, user["hashed_password"]):
            failed = await self._user_repo.record_failed_login(user_id)
            # Lock after 5 failures for 30 minutes
            if failed >= 5:
                lockout_time = datetime.now(timezone.utc) + timedelta(minutes=30)
                await self._user_repo.update_by_id(user_id, {"lockout_until": lockout_time})
                raise ValueError("Too many failed attempts. Account locked for 30 minutes.")
            raise ValueError(invalid_creds_msg)

        # Reset failed attempts on success
        await self._user_repo.reset_failed_login(user_id)

        # Issue tokens
        role = user["role"]
        access_token = create_access_token(subject=user_id, role=role)
        refresh_token, jti = create_refresh_token(subject=user_id, role=role)

        # Store refresh token in Redis
        await self._cache.set(
            refresh_token_key(user_id),
            jti,
            ttl=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        )

        # Update last login
        await self._user_repo.update_last_login(user_id)

        logger.info("User logged in", user_id=user_id, role=role)

        return AuthResponse(
            tokens=TokenResponse(
                access_token=access_token,
                refresh_token=refresh_token,
                expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            ),
            user=UserResponse(
                id=user_id,
                email=user["email"],
                full_name=user["full_name"],
                role=user["role"],
                status=user["status"],
                is_email_verified=user.get("is_email_verified", False),
                profile_picture_url=user.get("profile_picture_url"),
            ),
        )

    # ─────────────────────────────────────────────────────
    # Token Refresh
    # ─────────────────────────────────────────────────────

    async def refresh_access_token(self, refresh_token: str) -> TokenResponse:
        """
        Validate refresh token and issue a new access token.
        Implements token rotation — old refresh token is invalidated.
        """
        try:
            payload = decode_token(refresh_token)
        except ValueError as e:
            raise ValueError(str(e))

        if payload.get("type") != "refresh":
            raise ValueError("Invalid token type.")

        user_id = payload["sub"]
        jti = payload["jti"]

        # Verify this is the current stored refresh token
        stored_jti = await self._cache.get(refresh_token_key(user_id))
        if stored_jti != jti:
            raise ValueError("Refresh token has been revoked or already used.")

        user = await self._user_repo.find_by_id(user_id)
        if not user:
            raise ValueError("User not found.")

        # Issue new token pair (rotation)
        role = payload["role"]
        new_access_token = create_access_token(subject=user_id, role=role)
        new_refresh_token, new_jti = create_refresh_token(subject=user_id, role=role)

        await self._cache.set(
            refresh_token_key(user_id),
            new_jti,
            ttl=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        )

        return TokenResponse(
            access_token=new_access_token,
            refresh_token=new_refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    # ─────────────────────────────────────────────────────
    # Logout
    # ─────────────────────────────────────────────────────

    async def logout(self, user_id: str, jti: str) -> None:
        """
        Logout: blacklist the access token JTI and delete refresh token.
        """
        await self._cache.set(
            blacklist_token_key(jti),
            "1",
            ttl=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )
        await self._cache.delete(refresh_token_key(user_id))
        logger.info("User logged out", user_id=user_id)

    # ─────────────────────────────────────────────────────
    # Password Management
    # ─────────────────────────────────────────────────────

    async def forgot_password(self, email: str) -> None:
        """
        Send password reset email.
        Always returns success (prevents email enumeration).
        """
        user = await self._user_repo.find_by_email(email)
        if user:
            token = create_password_reset_token(email)
            reset_link = f"{settings.FRONTEND_URL}/reset-password?token={token}"
            try:
                from app.tasks.email_tasks import send_password_reset_email
                send_password_reset_email.delay(email, user["full_name"], reset_link)
            except Exception as e:
                logger.warning("Failed to queue reset email", error=str(e))

    async def reset_password(self, token: str, new_password: str) -> None:
        """Reset password using the reset token from email."""
        try:
            email = decode_password_reset_token(token)
        except ValueError:
            raise ValueError("Invalid or expired password reset link.")

        user = await self._user_repo.find_by_email(email)
        if not user:
            raise FileNotFoundError("User not found.")

        hashed = hash_password(new_password)
        await self._user_repo.update_password(str(user["_id"]), hashed)

        # Invalidate all sessions
        await self._cache.delete(refresh_token_key(str(user["_id"])))

        logger.info("Password reset successfully", email=email)

    async def change_password(
        self, user_id: str, current_password: str, new_password: str
    ) -> None:
        """Change password for authenticated user."""
        user = await self._user_repo.find_by_id(user_id)
        if not user:
            raise FileNotFoundError("User not found.")

        if not verify_password(current_password, user["hashed_password"]):
            raise ValueError("Current password is incorrect.")

        hashed = hash_password(new_password)
        await self._user_repo.update_password(user_id, hashed)

        # Invalidate all sessions (force re-login)
        await self._cache.delete(refresh_token_key(user_id))

        logger.info("Password changed", user_id=user_id)
