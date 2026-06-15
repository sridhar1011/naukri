"""Schemas package."""
from app.schemas.auth_schema import (
    RegisterRequest, LoginRequest, RefreshTokenRequest,
    OTPVerifyRequest, ResendOTPRequest,
    ForgotPasswordRequest, ResetPasswordRequest, ChangePasswordRequest,
    TokenResponse, UserResponse, AuthResponse, MessageResponse,
)
from app.schemas.candidate_schema import (
    CandidateProfileUpdateRequest, AddEducationRequest, AddExperienceRequest,
    AddSkillsRequest, AddCertificationRequest, AddProjectRequest,
    CandidateProfileResponse, ResumeUploadResponse,
    SkillSchema, EducationSchema, ExperienceSchema,
)
from app.schemas.domain_schemas import (
    CompanyCreateRequest, CompanyUpdateRequest, CompanyResponse,
    RecruiterUpdateRequest, RecruiterResponse,
    JobCreateRequest, JobUpdateRequest, JobFilterRequest, JobResponse,
    ApplicationCreateRequest, ApplicationStatusUpdateRequest, ApplicationResponse,
    NotificationResponse, MarkNotificationsReadRequest,
    AdminUserUpdateRequest, CompanyVerifyRequest, AdminDashboardStats,
    CandidateSearchRequest,
)

__all__ = [
    "RegisterRequest", "LoginRequest", "RefreshTokenRequest",
    "OTPVerifyRequest", "ResendOTPRequest",
    "ForgotPasswordRequest", "ResetPasswordRequest", "ChangePasswordRequest",
    "TokenResponse", "UserResponse", "AuthResponse", "MessageResponse",
    "CandidateProfileUpdateRequest", "AddEducationRequest", "AddExperienceRequest",
    "AddSkillsRequest", "AddCertificationRequest", "AddProjectRequest",
    "CandidateProfileResponse", "ResumeUploadResponse",
    "CompanyCreateRequest", "CompanyUpdateRequest", "CompanyResponse",
    "RecruiterUpdateRequest", "RecruiterResponse",
    "JobCreateRequest", "JobUpdateRequest", "JobFilterRequest", "JobResponse",
    "ApplicationCreateRequest", "ApplicationStatusUpdateRequest", "ApplicationResponse",
    "NotificationResponse", "MarkNotificationsReadRequest",
    "AdminUserUpdateRequest", "CompanyVerifyRequest", "AdminDashboardStats",
    "CandidateSearchRequest",
]
