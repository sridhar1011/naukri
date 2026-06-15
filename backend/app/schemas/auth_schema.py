"""
Authentication Schemas (Pydantic v2)
======================================
Request/response DTOs for all auth endpoints:
  - Register, Login, Token Refresh
  - OTP Verify, Forgot Password, Reset Password
"""
from typing import Optional
from pydantic import BaseModel, EmailStr, field_validator, model_validator

from app.models.user import UserRole
from app.utils.validators import validate_password_strength


# ─────────────────────────────────────────────────────────────────────────────
# Request Schemas
# ─────────────────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    """Register a new candidate or recruiter."""
    full_name: str
    email: EmailStr
    password: str
    role: UserRole = UserRole.CANDIDATE
    phone: Optional[str] = None

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        if len(v) > 100:
            raise ValueError("Full name must not exceed 100 characters.")
        return v

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return validate_password_strength(v)

    model_config = {"json_schema_extra": {
        "example": {
            "full_name": "Rahul Sharma",
            "email": "rahul.sharma@example.com",
            "password": "SecurePass@123",
            "role": "candidate",
            "phone": "+919876543210",
        }
    }}


class LoginRequest(BaseModel):
    """Login with email and password."""
    email: EmailStr
    password: str

    model_config = {"json_schema_extra": {
        "example": {
            "email": "rahul.sharma@example.com",
            "password": "SecurePass@123",
        }
    }}


class RefreshTokenRequest(BaseModel):
    """Request a new access token using a refresh token."""
    refresh_token: str


class OTPVerifyRequest(BaseModel):
    """Verify the OTP sent to email."""
    email: EmailStr
    otp: str

    @field_validator("otp")
    @classmethod
    def validate_otp(cls, v: str) -> str:
        v = v.strip()
        if not v.isdigit() or len(v) != 6:
            raise ValueError("OTP must be a 6-digit number.")
        return v


class ResendOTPRequest(BaseModel):
    """Resend OTP to email."""
    email: EmailStr


class ForgotPasswordRequest(BaseModel):
    """Send a password reset link to email."""
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """Reset password using the token from the reset email."""
    token: str
    new_password: str
    confirm_password: str

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        return validate_password_strength(v)

    @model_validator(mode="after")
    def passwords_match(self) -> "ResetPasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


class ChangePasswordRequest(BaseModel):
    """Change password for an authenticated user."""
    current_password: str
    new_password: str
    confirm_password: str

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        return validate_password_strength(v)

    @model_validator(mode="after")
    def passwords_match(self) -> "ChangePasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


# ─────────────────────────────────────────────────────────────────────────────
# Response Schemas
# ─────────────────────────────────────────────────────────────────────────────

class TokenResponse(BaseModel):
    """Access + refresh token pair returned on login/register."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds until access token expiry


class UserResponse(BaseModel):
    """Safe user object returned in auth responses."""
    id: str
    email: str
    full_name: str
    role: str
    status: str
    is_email_verified: bool
    profile_picture_url: Optional[str] = None
    created_at: Optional[str] = None


class AuthResponse(BaseModel):
    """Full authentication response: tokens + user."""
    tokens: TokenResponse
    user: UserResponse


class MessageResponse(BaseModel):
    """Simple message-only response."""
    message: str
