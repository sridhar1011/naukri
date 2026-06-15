"""
Candidate Schemas (Pydantic v2)
=================================
Request/response DTOs for candidate profile management:
  - Profile read/update
  - Education, Experience, Skills, Certifications, Projects (CRUD)
  - Resume upload response
  - Profile completion
"""
from datetime import date
from typing import List, Optional
from pydantic import BaseModel, HttpUrl, field_validator


# ─────────────────────────────────────────────────────────────────────────────
# Embedded Sub-schemas
# ─────────────────────────────────────────────────────────────────────────────

class SkillSchema(BaseModel):
    name: str
    level: Optional[str] = None       # beginner | intermediate | expert
    years: Optional[float] = None


class LocationSchema(BaseModel):
    city: Optional[str] = None
    state: Optional[str] = None
    country: str = "India"
    pincode: Optional[str] = None


class SocialLinksSchema(BaseModel):
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None
    twitter: Optional[str] = None


class EducationSchema(BaseModel):
    degree: str
    institution: str
    field_of_study: Optional[str] = None
    start_year: int
    end_year: Optional[int] = None
    grade: Optional[str] = None
    is_current: bool = False
    description: Optional[str] = None

    @field_validator("start_year", "end_year", mode="before")
    @classmethod
    def validate_year(cls, v):
        if v is not None and (v < 1950 or v > 2030):
            raise ValueError("Year must be between 1950 and 2030.")
        return v


class ExperienceSchema(BaseModel):
    title: str
    company: str
    employment_type: Optional[str] = None
    location: Optional[str] = None
    start_date: date
    end_date: Optional[date] = None
    is_current: bool = False
    description: Optional[str] = None
    achievements: List[str] = []

    @field_validator("end_date", mode="before")
    @classmethod
    def end_date_after_start(cls, v, info):
        if v and info.data.get("start_date") and v < info.data["start_date"]:
            raise ValueError("End date must be after start date.")
        return v


class CertificationSchema(BaseModel):
    name: str
    issuer: str
    issue_date: Optional[date] = None
    expiry_date: Optional[date] = None
    credential_id: Optional[str] = None
    credential_url: Optional[str] = None


class ProjectSchema(BaseModel):
    name: str
    description: Optional[str] = None
    tech_stack: List[str] = []
    project_url: Optional[str] = None
    repo_url: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    is_ongoing: bool = False


class LanguageSchema(BaseModel):
    name: str
    proficiency: str = "conversational"  # basic | conversational | fluent | native


# ─────────────────────────────────────────────────────────────────────────────
# Profile Request Schemas
# ─────────────────────────────────────────────────────────────────────────────

class CandidateProfileUpdateRequest(BaseModel):
    """Update candidate's main profile fields."""
    headline: Optional[str] = None
    bio: Optional[str] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    location: Optional[LocationSchema] = None
    total_experience_years: Optional[float] = None
    current_salary: Optional[int] = None
    expected_salary: Optional[int] = None
    notice_period: Optional[str] = None
    is_actively_looking: Optional[bool] = None
    preferred_employment_types: Optional[List[str]] = None
    preferred_locations: Optional[List[str]] = None
    social_links: Optional[SocialLinksSchema] = None
    languages: Optional[List[LanguageSchema]] = None

    @field_validator("headline")
    @classmethod
    def validate_headline(cls, v):
        if v and len(v) > 120:
            raise ValueError("Headline must not exceed 120 characters.")
        return v

    @field_validator("bio")
    @classmethod
    def validate_bio(cls, v):
        if v and len(v) > 2000:
            raise ValueError("Bio must not exceed 2000 characters.")
        return v


class AddEducationRequest(BaseModel):
    education: EducationSchema


class AddExperienceRequest(BaseModel):
    experience: ExperienceSchema


class AddSkillsRequest(BaseModel):
    skills: List[SkillSchema]

    @field_validator("skills")
    @classmethod
    def validate_skills(cls, v):
        if len(v) > 30:
            raise ValueError("Cannot add more than 30 skills.")
        return v


class AddCertificationRequest(BaseModel):
    certification: CertificationSchema


class AddProjectRequest(BaseModel):
    project: ProjectSchema


# ─────────────────────────────────────────────────────────────────────────────
# Response Schemas
# ─────────────────────────────────────────────────────────────────────────────

class CandidateProfileResponse(BaseModel):
    """Full candidate profile response."""
    id: str
    user_id: str
    headline: Optional[str]
    bio: Optional[str]
    location: Optional[LocationSchema]
    total_experience_years: float
    current_salary: Optional[int]
    expected_salary: Optional[int]
    notice_period: Optional[str]
    is_actively_looking: bool
    preferred_employment_types: List[str]
    preferred_locations: List[str]
    skills: List[SkillSchema]
    education: List[EducationSchema]
    experience: List[ExperienceSchema]
    certifications: List[CertificationSchema]
    projects: List[ProjectSchema]
    languages: List[LanguageSchema]
    social_links: SocialLinksSchema
    resume_url: Optional[str]
    profile_completion: int
    created_at: Optional[str]
    updated_at: Optional[str]


class ResumeUploadResponse(BaseModel):
    """Response after resume upload and parsing trigger."""
    resume_url: str
    filename: str
    size_bytes: int
    message: str
    parse_task_id: Optional[str] = None
