"""
Job, Company, Recruiter, Application, Notification, Admin Schemas (Pydantic v2)
==================================================================================
All remaining domain DTOs.
"""
from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, HttpUrl, field_validator

from app.models.domain_models import (
    ApplicationStatus,
    CompanySize,
    ExperienceLevel,
    JobStatus,
    JobType,
    NotificationType,
)


# ─────────────────────────────────────────────────────────────────────────────
# Company Schemas
# ─────────────────────────────────────────────────────────────────────────────

class CompanyLocationSchema(BaseModel):
    city: Optional[str] = None
    state: Optional[str] = None
    country: str = "India"


class CompanyCreateRequest(BaseModel):
    name: str
    website: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    size: CompanySize = CompanySize.STARTUP
    founded_year: Optional[int] = None
    headquarters: Optional[CompanyLocationSchema] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v):
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Company name must be at least 2 characters.")
        return v


class CompanyUpdateRequest(BaseModel):
    description: Optional[str] = None
    website: Optional[str] = None
    industry: Optional[str] = None
    size: Optional[CompanySize] = None
    founded_year: Optional[int] = None
    headquarters: Optional[CompanyLocationSchema] = None


class CompanyResponse(BaseModel):
    id: str
    name: str
    slug: str
    description: Optional[str]
    website: Optional[str]
    logo_url: Optional[str]
    industry: Optional[str]
    size: str
    founded_year: Optional[int]
    headquarters: Optional[CompanyLocationSchema]
    verification_status: str
    active_jobs_count: int
    is_featured: bool
    created_at: Optional[str]


# ─────────────────────────────────────────────────────────────────────────────
# Recruiter Schemas
# ─────────────────────────────────────────────────────────────────────────────

class RecruiterUpdateRequest(BaseModel):
    designation: Optional[str] = None
    department: Optional[str] = None


class RecruiterResponse(BaseModel):
    id: str
    user_id: str
    company_id: Optional[str]
    designation: Optional[str]
    department: Optional[str]
    jobs_posted_count: int
    subscription_plan: str
    created_at: Optional[str]


# ─────────────────────────────────────────────────────────────────────────────
# Job Schemas
# ─────────────────────────────────────────────────────────────────────────────

class JobLocationSchema(BaseModel):
    city: Optional[str] = None
    state: Optional[str] = None
    country: str = "India"
    is_remote: bool = False


class JobCreateRequest(BaseModel):
    title: str
    description: str
    responsibilities: List[str] = []
    requirements: List[str] = []
    skills_required: List[str]
    nice_to_have_skills: List[str] = []
    location: JobLocationSchema
    job_type: JobType = JobType.FULL_TIME
    experience_level: ExperienceLevel = ExperienceLevel.JUNIOR
    min_experience_years: int = 0
    max_experience_years: Optional[int] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    is_salary_disclosed: bool = True
    openings: int = 1
    application_deadline: Optional[date] = None
    perks: List[str] = []
    education_required: Optional[str] = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, v):
        if len(v.strip()) < 3:
            raise ValueError("Job title must be at least 3 characters.")
        return v.strip()

    @field_validator("skills_required")
    @classmethod
    def validate_skills(cls, v):
        if not v:
            raise ValueError("At least one skill is required.")
        if len(v) > 20:
            raise ValueError("Maximum 20 skills allowed.")
        return v

    @field_validator("salary_max")
    @classmethod
    def salary_max_gt_min(cls, v, info):
        if v and info.data.get("salary_min") and v < info.data["salary_min"]:
            raise ValueError("Maximum salary must be greater than minimum salary.")
        return v


class JobUpdateRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    responsibilities: Optional[List[str]] = None
    requirements: Optional[List[str]] = None
    skills_required: Optional[List[str]] = None
    nice_to_have_skills: Optional[List[str]] = None
    location: Optional[JobLocationSchema] = None
    job_type: Optional[JobType] = None
    experience_level: Optional[ExperienceLevel] = None
    min_experience_years: Optional[int] = None
    max_experience_years: Optional[int] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    is_salary_disclosed: Optional[bool] = None
    openings: Optional[int] = None
    application_deadline: Optional[date] = None
    status: Optional[JobStatus] = None
    perks: Optional[List[str]] = None


class JobFilterRequest(BaseModel):
    """Query parameters for job search and filtering."""
    q: Optional[str] = None              # full-text search
    location: Optional[str] = None
    job_type: Optional[JobType] = None
    experience_level: Optional[ExperienceLevel] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    skills: Optional[List[str]] = None
    company_id: Optional[str] = None
    is_remote: Optional[bool] = None
    posted_within_days: Optional[int] = None  # 1, 7, 30


class JobResponse(BaseModel):
    id: str
    title: str
    company_id: str
    company_name: Optional[str] = None
    company_logo: Optional[str] = None
    recruiter_id: str
    description: str
    skills_required: List[str]
    location: JobLocationSchema
    job_type: str
    experience_level: str
    min_experience_years: int
    salary_min: Optional[int]
    salary_max: Optional[int]
    is_salary_disclosed: bool
    openings: int
    status: str
    views_count: int
    applications_count: int
    is_featured: bool
    application_deadline: Optional[str]
    created_at: Optional[str]
    updated_at: Optional[str]


# ─────────────────────────────────────────────────────────────────────────────
# Application Schemas
# ─────────────────────────────────────────────────────────────────────────────

class ApplicationCreateRequest(BaseModel):
    job_id: str
    cover_letter: Optional[str] = None
    use_profile_resume: bool = True

    @field_validator("cover_letter")
    @classmethod
    def validate_cover_letter(cls, v):
        if v and len(v) > 3000:
            raise ValueError("Cover letter must not exceed 3000 characters.")
        return v


class ApplicationStatusUpdateRequest(BaseModel):
    status: ApplicationStatus
    note: Optional[str] = None
    interview_scheduled_at: Optional[datetime] = None
    interview_link: Optional[str] = None


class ApplicationResponse(BaseModel):
    id: str
    job_id: str
    candidate_id: str
    status: str
    cover_letter: Optional[str]
    resume_url: Optional[str]
    is_shortlisted: bool
    applied_at: Optional[str]
    updated_at: Optional[str]
    # Enriched fields (joined from job/candidate)
    job_title: Optional[str] = None
    company_name: Optional[str] = None
    candidate_name: Optional[str] = None


# ─────────────────────────────────────────────────────────────────────────────
# Notification Schemas
# ─────────────────────────────────────────────────────────────────────────────

class NotificationResponse(BaseModel):
    id: str
    type: str
    title: str
    message: str
    action_url: Optional[str]
    is_read: bool
    created_at: Optional[str]


class MarkNotificationsReadRequest(BaseModel):
    notification_ids: List[str] = []
    mark_all: bool = False


# ─────────────────────────────────────────────────────────────────────────────
# Admin Schemas
# ─────────────────────────────────────────────────────────────────────────────

class AdminUserUpdateRequest(BaseModel):
    status: Optional[str] = None
    role: Optional[str] = None


class CompanyVerifyRequest(BaseModel):
    action: str  # "approve" | "reject"
    reason: Optional[str] = None


class AdminDashboardStats(BaseModel):
    total_users: int
    total_candidates: int
    total_recruiters: int
    total_companies: int
    total_jobs: int
    total_applications: int
    active_jobs: int
    pending_company_verifications: int
    new_users_today: int
    new_jobs_today: int


class CandidateSearchRequest(BaseModel):
    """Recruiter searches for candidates."""
    q: Optional[str] = None              # keyword in name / headline
    skills: Optional[List[str]] = None
    location: Optional[str] = None
    min_experience: Optional[float] = None
    max_experience: Optional[float] = None
    min_salary: Optional[int] = None
    max_salary: Optional[int] = None
    notice_period: Optional[str] = None
    is_actively_looking: Optional[bool] = None
