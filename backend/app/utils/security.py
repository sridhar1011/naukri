"""
Security Utilities
===================
Handles all cryptographic operations:
  - Password hashing and verification (bcrypt via passlib)
  - JWT access token creation and decoding
  - JWT refresh token creation and decoding
  - OTP generation (6-digit TOTP-compatible)
  - Token blacklist check via Redis
"""
import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import uuid4

import structlog
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config.settings import settings

logger = structlog.get_logger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Password Hashing
# ─────────────────────────────────────────────────────────────────────────────

# bcrypt with deprecation="auto" — auto-upgrades old hashes
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password using bcrypt."""
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


# ─────────────────────────────────────────────────────────────────────────────
# JWT Tokens
# ─────────────────────────────────────────────────────────────────────────────

def create_access_token(
    subject: str,
    role: str,
    extra_claims: Optional[dict] = None,
) -> str:
    """
    Create a short-lived JWT access token.

    Args:
        subject: The user's ID (string representation of MongoDB ObjectId)
        role: User role (candidate | recruiter | admin)
        extra_claims: Optional additional claims to embed in the token

    Returns:
        Signed JWT string
    """
    jti = str(uuid4())  # Unique token ID for blacklisting
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": subject,
        "role": role,
        "jti": jti,
        "type": "access",
        "iat": datetime.now(timezone.utc),
        "exp": expire,
    }

    if extra_claims:
        payload.update(extra_claims)

    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(subject: str, role: str) -> tuple[str, str]:
    """
    Create a long-lived JWT refresh token.

    Returns:
        Tuple of (token_string, jti)
    """
    jti = str(uuid4())
    expire = datetime.now(timezone.utc) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )

    payload = {
        "sub": subject,
        "role": role,
        "jti": jti,
        "type": "refresh",
        "iat": datetime.now(timezone.utc),
        "exp": expire,
    }

    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return token, jti


def decode_token(token: str) -> dict:
    """
    Decode and validate a JWT token.

    Raises:
        ValueError: If the token is invalid, expired, or malformed
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        return payload
    except JWTError as e:
        logger.warning("JWT decode failed", error=str(e))
        raise ValueError(f"Invalid or expired token: {str(e)}")


def create_password_reset_token(email: str) -> str:
    """Create a short-lived token for password reset links."""
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
    )
    payload = {
        "sub": email,
        "type": "password_reset",
        "jti": str(uuid4()),
        "exp": expire,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_password_reset_token(token: str) -> str:
    """
    Decode a password reset token and return the email.

    Raises:
        ValueError: If token is invalid or not a password reset token
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        if payload.get("type") != "password_reset":
            raise ValueError("Invalid token type")
        return payload["sub"]  # email
    except JWTError as e:
        raise ValueError(f"Invalid or expired reset token: {str(e)}")


# ─────────────────────────────────────────────────────────────────────────────
# OTP Generation
# ─────────────────────────────────────────────────────────────────────────────

def generate_otp(length: int = 6) -> str:
    """
    Generate a cryptographically secure numeric OTP.

    Uses secrets.choice for uniform distribution (no bias).
    """
    digits = string.digits
    return "".join(secrets.choice(digits) for _ in range(length))


def generate_secure_token(length: int = 32) -> str:
    """Generate a URL-safe cryptographic random token."""
    return secrets.token_urlsafe(length)
