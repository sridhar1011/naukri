"""
User MongoDB Document Models
==============================
Pure Python dataclass-style factories for building MongoDB documents.
These are NOT Pydantic models — use schemas/ for request/response validation.

Roles:
  - candidate: Job seeker
  - recruiter: HR / Talent Acquisition
  - admin: Platform administrator
"""
from datetime import datetime, timezone
from enum import Enum


class UserRole(str, Enum):
    CANDIDATE = "candidate"
    RECRUITER = "recruiter"
    ADMIN = "admin"


class UserStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING_VERIFICATION = "pending_verification"


def new_user_document(
    email: str,
    hashed_password: str,
    full_name: str,
    role: UserRole = UserRole.CANDIDATE,
    phone: str | None = None,
) -> dict:
    """
    Build a new user MongoDB document.

    This is the core user record — profile details live in
    the candidates / recruiters collection, linked by user_id.
    """
    now = datetime.now(timezone.utc)
    return {
        "email": email.lower().strip(),
        "hashed_password": hashed_password,
        "full_name": full_name.strip(),
        "role": role.value,
        "phone": phone,
        "status": UserStatus.PENDING_VERIFICATION.value,
        "is_email_verified": False,
        "is_phone_verified": False,
        "profile_picture_url": None,
        "last_login_at": None,
        "login_count": 0,
        "failed_login_attempts": 0,
        "lockout_until": None,
        "created_at": now,
        "updated_at": now,
    }


def serialize_user(doc: dict) -> dict:
    """
    Convert a MongoDB user document to a safe dict for API responses.
    Strips sensitive fields (hashed_password, lockout info).
    """
    if not doc:
        return {}
    return {
        "id": str(doc["_id"]),
        "email": doc.get("email"),
        "full_name": doc.get("full_name"),
        "role": doc.get("role"),
        "phone": doc.get("phone"),
        "status": doc.get("status"),
        "is_email_verified": doc.get("is_email_verified", False),
        "is_phone_verified": doc.get("is_phone_verified", False),
        "profile_picture_url": doc.get("profile_picture_url"),
        "last_login_at": doc.get("last_login_at"),
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
    }
