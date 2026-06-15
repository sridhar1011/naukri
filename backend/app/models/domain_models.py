"""
Recruiter, Company, Job, Application, Notification Models
============================================================
MongoDB document factories for all domain entities.
"""
from datetime import datetime, timezone
from enum import Enum


# ─────────────────────────────────────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────────────────────────────────────

class CompanySize(str, Enum):
    STARTUP = "1-10"
    SMALL = "11-50"
    MEDIUM = "51-200"
    LARGE = "201-1000"
    ENTERPRISE = "1000+"


class CompanyVerificationStatus(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


class JobStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    CLOSED = "closed"
    EXPIRED = "expired"


class JobType(str, Enum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    FREELANCE = "freelance"
    INTERNSHIP = "internship"
    REMOTE = "remote"
    HYBRID = "hybrid"


class ExperienceLevel(str, Enum):
    FRESHER = "fresher"
    JUNIOR = "1-3 years"
    MID = "3-5 years"
    SENIOR = "5-10 years"
    LEAD = "10+ years"


class ApplicationStatus(str, Enum):
    APPLIED = "applied"
    UNDER_REVIEW = "under_review"
    SHORTLISTED = "shortlisted"
    INTERVIEW_SCHEDULED = "interview_scheduled"
    INTERVIEW_COMPLETED = "interview_completed"
    OFFER_EXTENDED = "offer_extended"
    OFFER_ACCEPTED = "offer_accepted"
    OFFER_REJECTED = "offer_rejected"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class NotificationType(str, Enum):
    APPLICATION_UPDATE = "application_update"
    JOB_RECOMMENDATION = "job_recommendation"
    MESSAGE = "message"
    INTERVIEW_SCHEDULED = "interview_scheduled"
    OFFER = "offer"
    SYSTEM = "system"
    PROFILE_VIEW = "profile_view"


# ─────────────────────────────────────────────────────────────────────────────
# Recruiter Document
# ─────────────────────────────────────────────────────────────────────────────

def new_recruiter_document(user_id: str, company_id: str | None = None) -> dict:
    """Build a recruiter profile document."""
    now = datetime.now(timezone.utc)
    return {
        "user_id": user_id,
        "company_id": company_id,
        "designation": None,
        "department": None,
        "is_company_admin": False,
        "jobs_posted_count": 0,
        "total_hires": 0,
        "subscription_plan": "free",
        "subscription_expires_at": None,
        "created_at": now,
        "updated_at": now,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Company Document
# ─────────────────────────────────────────────────────────────────────────────

def new_company_document(
    name: str,
    slug: str,
    recruiter_id: str,
    website: str | None = None,
) -> dict:
    """Build a company document."""
    now = datetime.now(timezone.utc)
    return {
        "name": name,
        "slug": slug,
        "description": None,
        "website": website,
        "logo_url": None,
        "cover_image_url": None,
        "industry": None,
        "size": CompanySize.STARTUP.value,
        "founded_year": None,
        "headquarters": {
            "city": None,
            "state": None,
            "country": "India",
        },
        "offices": [],
        "social_links": {
            "linkedin": None,
            "twitter": None,
            "glassdoor": None,
        },
        "recruiter_id": recruiter_id,    # primary recruiter / admin
        "recruiters": [recruiter_id],    # all recruiters associated
        "verification_status": CompanyVerificationStatus.PENDING.value,
        "verification_documents": [],
        "verified_at": None,
        "is_featured": False,
        "total_jobs_posted": 0,
        "active_jobs_count": 0,
        "created_at": now,
        "updated_at": now,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Job Document
# ─────────────────────────────────────────────────────────────────────────────

def new_job_document(
    title: str,
    company_id: str,
    recruiter_id: str,
    description: str,
    skills_required: list[str],
    location: dict,
    job_type: str,
    experience_level: str,
    salary_min: int | None = None,
    salary_max: int | None = None,
) -> dict:
    """Build a job posting document."""
    now = datetime.now(timezone.utc)
    return {
        "title": title,
        "company_id": company_id,
        "recruiter_id": recruiter_id,
        "description": description,
        "responsibilities": [],
        "requirements": [],
        "skills_required": skills_required,
        "nice_to_have_skills": [],
        "location": {
            "city": location.get("city"),
            "state": location.get("state"),
            "country": location.get("country", "India"),
            "is_remote": location.get("is_remote", False),
        },
        "job_type": job_type,
        "experience_level": experience_level,
        "min_experience_years": 0,
        "max_experience_years": None,
        "salary_min": salary_min,
        "salary_max": salary_max,
        "salary_currency": "INR",
        "is_salary_disclosed": salary_min is not None,
        "openings": 1,
        "application_deadline": None,
        "status": JobStatus.ACTIVE.value,
        "perks": [],
        "education_required": None,
        "views_count": 0,
        "applications_count": 0,
        "is_featured": False,
        "created_at": now,
        "updated_at": now,
        "expires_at": None,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Application Document
# ─────────────────────────────────────────────────────────────────────────────

def new_application_document(
    job_id: str,
    candidate_id: str,
    user_id: str,
    resume_url: str | None = None,
    cover_letter: str | None = None,
) -> dict:
    """Build a job application document."""
    now = datetime.now(timezone.utc)
    return {
        "job_id": job_id,
        "candidate_id": candidate_id,
        "user_id": user_id,
        "resume_url": resume_url,
        "cover_letter": cover_letter,
        "status": ApplicationStatus.APPLIED.value,
        "status_history": [
            {
                "status": ApplicationStatus.APPLIED.value,
                "changed_at": now,
                "changed_by": user_id,
                "note": None,
            }
        ],
        "interview_scheduled_at": None,
        "interview_link": None,
        "offer_details": None,
        "recruiter_notes": None,
        "is_shortlisted": False,
        "applied_at": now,
        "updated_at": now,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Notification Document
# ─────────────────────────────────────────────────────────────────────────────

def new_notification_document(
    user_id: str,
    notification_type: NotificationType,
    title: str,
    message: str,
    action_url: str | None = None,
    metadata: dict | None = None,
) -> dict:
    """Build a notification document."""
    now = datetime.now(timezone.utc)
    return {
        "user_id": user_id,
        "type": notification_type.value,
        "title": title,
        "message": message,
        "action_url": action_url,
        "metadata": metadata or {},
        "is_read": False,
        "read_at": None,
        "created_at": now,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Serializers
# ─────────────────────────────────────────────────────────────────────────────

def serialize_doc(doc: dict) -> dict:
    """Generic MongoDB document serializer — converts _id to id string."""
    if not doc:
        return {}
    result = dict(doc)
    if "_id" in result:
        result["id"] = str(result.pop("_id"))
    return result
