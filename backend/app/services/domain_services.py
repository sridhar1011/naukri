"""
Candidate, Job, Company, Application, Admin, Notification Services
====================================================================
Core business logic for all domain entities.
"""
import hashlib
from typing import List, Optional, Tuple
from datetime import datetime, timezone

import structlog
import redis.asyncio as aioredis
from motor.motor_asyncio import AsyncIOMotorDatabase
from python_slugify import slugify

from app.config.settings import settings
from app.database.redis_client import RedisCache, job_cache_key, job_list_cache_key
from app.models.candidate import calculate_profile_completion, serialize_candidate
from app.models.domain_models import (
    new_company_document, new_job_document, new_application_document,
    new_notification_document, new_recruiter_document,
    NotificationType, JobStatus, serialize_doc,
)
from app.repositories.domain_repositories import (
    CandidateRepository, CompanyRepository, RecruiterRepository,
    JobRepository, ApplicationRepository, NotificationRepository,
)
from app.repositories.user_repository import UserRepository
from app.schemas.candidate_schema import CandidateProfileUpdateRequest
from app.schemas.domain_schemas import (
    CompanyCreateRequest, CompanyUpdateRequest,
    JobCreateRequest, JobUpdateRequest, JobFilterRequest,
    ApplicationCreateRequest, ApplicationStatusUpdateRequest,
    CandidateSearchRequest,
)

logger = structlog.get_logger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Candidate Service
# ─────────────────────────────────────────────────────────────────────────────

class CandidateService:
    """Business logic for candidate profile management."""

    def __init__(self, db: AsyncIOMotorDatabase, redis: aioredis.Redis):
        self._candidate_repo = CandidateRepository(db)
        self._user_repo = UserRepository(db)
        self._cache = RedisCache(redis)

    async def get_profile(self, user_id: str) -> dict:
        """Retrieve candidate profile by user_id."""
        profile = await self._candidate_repo.find_by_user_id(user_id)
        if not profile:
            raise FileNotFoundError("Candidate profile not found.")
        return serialize_candidate(profile)

    async def update_profile(self, user_id: str, data: CandidateProfileUpdateRequest) -> dict:
        """Update candidate profile fields."""
        profile = await self._candidate_repo.find_by_user_id(user_id)
        if not profile:
            raise FileNotFoundError("Candidate profile not found.")

        candidate_id = str(profile["_id"])
        update_data = data.model_dump(exclude_unset=True, exclude_none=True)

        # Flatten nested Pydantic models
        if "location" in update_data:
            update_data["location"] = update_data["location"]
        if "social_links" in update_data:
            update_data["social_links"] = update_data["social_links"]

        await self._candidate_repo.update_by_id(candidate_id, update_data)

        # Recalculate completion
        updated = await self._candidate_repo.find_by_user_id(user_id)
        score = calculate_profile_completion(updated)
        await self._candidate_repo.update_profile_completion(candidate_id, score)

        return serialize_candidate({**updated, "profile_completion": score})

    async def add_education(self, user_id: str, education: dict) -> dict:
        profile = await self._get_profile_or_raise(user_id)
        await self._candidate_repo.push_to_array(str(profile["_id"]), "education", education)
        return await self._refresh_and_return(user_id, str(profile["_id"]))

    async def add_experience(self, user_id: str, experience: dict) -> dict:
        # Convert date objects to string for MongoDB storage
        exp = dict(experience)
        for date_field in ("start_date", "end_date"):
            if exp.get(date_field):
                exp[date_field] = str(exp[date_field])
        profile = await self._get_profile_or_raise(user_id)
        await self._candidate_repo.push_to_array(str(profile["_id"]), "experience", exp)
        return await self._refresh_and_return(user_id, str(profile["_id"]))

    async def update_skills(self, user_id: str, skills: List[dict]) -> dict:
        profile = await self._get_profile_or_raise(user_id)
        await self._candidate_repo.update_by_id(str(profile["_id"]), {"skills": skills})
        return await self._refresh_and_return(user_id, str(profile["_id"]))

    async def add_certification(self, user_id: str, cert: dict) -> dict:
        profile = await self._get_profile_or_raise(user_id)
        await self._candidate_repo.push_to_array(str(profile["_id"]), "certifications", cert)
        return await self._refresh_and_return(user_id, str(profile["_id"]))

    async def add_project(self, user_id: str, project: dict) -> dict:
        profile = await self._get_profile_or_raise(user_id)
        await self._candidate_repo.push_to_array(str(profile["_id"]), "projects", project)
        return await self._refresh_and_return(user_id, str(profile["_id"]))

    async def save_job(self, user_id: str, job_id: str) -> bool:
        profile = await self._get_profile_or_raise(user_id)
        return await self._candidate_repo.save_job(str(profile["_id"]), job_id)

    async def unsave_job(self, user_id: str, job_id: str) -> bool:
        profile = await self._get_profile_or_raise(user_id)
        return await self._candidate_repo.unsave_job(str(profile["_id"]), job_id)

    async def get_saved_jobs(self, user_id: str) -> List[str]:
        profile = await self._get_profile_or_raise(user_id)
        return profile.get("saved_jobs", [])

    async def _get_profile_or_raise(self, user_id: str) -> dict:
        profile = await self._candidate_repo.find_by_user_id(user_id)
        if not profile:
            raise FileNotFoundError("Candidate profile not found.")
        return profile

    async def _refresh_and_return(self, user_id: str, candidate_id: str) -> dict:
        updated = await self._candidate_repo.find_by_user_id(user_id)
        score = calculate_profile_completion(updated)
        await self._candidate_repo.update_profile_completion(candidate_id, score)
        return serialize_candidate({**updated, "profile_completion": score})


# ─────────────────────────────────────────────────────────────────────────────
# Company Service
# ─────────────────────────────────────────────────────────────────────────────

class CompanyService:
    """Business logic for company management."""

    def __init__(self, db: AsyncIOMotorDatabase, redis: aioredis.Redis):
        self._company_repo = CompanyRepository(db)
        self._recruiter_repo = RecruiterRepository(db)

    async def create_company(self, recruiter_user_id: str, data: CompanyCreateRequest) -> dict:
        """Register a new company and link it to the recruiter."""
        recruiter = await self._recruiter_repo.find_by_user_id(recruiter_user_id)
        if not recruiter:
            raise FileNotFoundError("Recruiter profile not found.")
        if recruiter.get("company_id"):
            raise ValueError("You have already registered a company.")

        # Generate unique slug
        base_slug = slugify(data.name)
        slug = base_slug
        counter = 1
        while await self._company_repo.find_by_slug(slug):
            slug = f"{base_slug}-{counter}"
            counter += 1

        recruiter_id = str(recruiter["_id"])
        company_doc = new_company_document(
            name=data.name,
            slug=slug,
            recruiter_id=recruiter_id,
            website=data.website,
        )

        # Merge additional fields
        if data.description:
            company_doc["description"] = data.description
        if data.industry:
            company_doc["industry"] = data.industry
        if data.size:
            company_doc["size"] = data.size.value
        if data.founded_year:
            company_doc["founded_year"] = data.founded_year
        if data.headquarters:
            company_doc["headquarters"] = data.headquarters.model_dump()

        company_id = await self._company_repo.create(company_doc)

        # Link company to recruiter
        await self._recruiter_repo.assign_company(recruiter_id, company_id)

        created = await self._company_repo.find_by_id(company_id)
        return serialize_doc(created)

    async def get_company(self, company_id: str) -> dict:
        company = await self._company_repo.find_by_id(company_id)
        if not company:
            raise FileNotFoundError("Company not found.")
        return serialize_doc(company)

    async def update_company(
        self, company_id: str, recruiter_user_id: str, data: CompanyUpdateRequest
    ) -> dict:
        recruiter = await self._recruiter_repo.find_by_user_id(recruiter_user_id)
        if not recruiter or recruiter.get("company_id") != company_id:
            raise PermissionError("You do not have permission to edit this company.")

        update = data.model_dump(exclude_unset=True, exclude_none=True)
        await self._company_repo.update_by_id(company_id, update)
        return await self.get_company(company_id)

    async def list_companies(self, skip: int = 0, limit: int = 20) -> Tuple[List[dict], int]:
        docs, total = await self._company_repo.find_many(
            {"verification_status": "verified"}, skip=skip, limit=limit
        )
        return [serialize_doc(d) for d in docs], total


# ─────────────────────────────────────────────────────────────────────────────
# Job Service
# ─────────────────────────────────────────────────────────────────────────────

class JobService:
    """Business logic for job postings."""

    def __init__(self, db: AsyncIOMotorDatabase, redis: aioredis.Redis):
        self._job_repo = JobRepository(db)
        self._company_repo = CompanyRepository(db)
        self._recruiter_repo = RecruiterRepository(db)
        self._candidate_repo = CandidateRepository(db)
        self._cache = RedisCache(redis)

    async def create_job(self, recruiter_user_id: str, data: JobCreateRequest) -> dict:
        """Post a new job (recruiter must have a verified company)."""
        recruiter = await self._recruiter_repo.find_by_user_id(recruiter_user_id)
        if not recruiter:
            raise FileNotFoundError("Recruiter profile not found.")

        company_id = recruiter.get("company_id")
        if not company_id:
            raise ValueError("Please register your company before posting jobs.")

        company = await self._company_repo.find_by_id(company_id)
        if not company or company.get("verification_status") != "verified":
            raise ValueError("Your company must be verified before posting jobs.")

        recruiter_id = str(recruiter["_id"])
        job_doc = new_job_document(
            title=data.title,
            company_id=company_id,
            recruiter_id=recruiter_id,
            description=data.description,
            skills_required=data.skills_required,
            location=data.location.model_dump(),
            job_type=data.job_type.value,
            experience_level=data.experience_level.value,
            salary_min=data.salary_min,
            salary_max=data.salary_max,
        )

        # Merge remaining fields
        job_doc.update({
            "responsibilities": data.responsibilities,
            "requirements": data.requirements,
            "nice_to_have_skills": data.nice_to_have_skills,
            "min_experience_years": data.min_experience_years,
            "max_experience_years": data.max_experience_years,
            "is_salary_disclosed": data.is_salary_disclosed,
            "openings": data.openings,
            "perks": data.perks,
            "education_required": data.education_required,
            "application_deadline": str(data.application_deadline) if data.application_deadline else None,
        })

        job_id = await self._job_repo.create(job_doc)

        # Update recruiter and company counters
        await self._recruiter_repo.increment_jobs_posted(recruiter_id)
        await self._company_repo.increment_active_jobs(company_id, 1)

        created = await self._job_repo.find_by_id(job_id)
        return serialize_doc(created)

    async def get_job(self, job_id: str, increment_views: bool = False) -> dict:
        """Get job by ID with optional view count increment."""
        # Try cache first
        cached = await self._cache.get(job_cache_key(job_id))
        if cached and not increment_views:
            return cached

        job = await self._job_repo.find_by_id(job_id)
        if not job:
            raise FileNotFoundError("Job not found.")
        if job.get("status") == JobStatus.DRAFT.value:
            raise FileNotFoundError("Job not found.")

        if increment_views:
            await self._job_repo.increment_views(job_id)

        # Enrich with company name
        company = await self._company_repo.find_by_id(job.get("company_id", ""))
        result = serialize_doc(job)
        if company:
            result["company_name"] = company.get("name")
            result["company_logo"] = company.get("logo_url")

        # Cache for 5 minutes
        await self._cache.set(job_cache_key(job_id), result, ttl=300)
        return result

    async def search_jobs(self, filters: JobFilterRequest, skip: int = 0, limit: int = 20):
        """Search and filter jobs with caching."""
        filters_hash = hashlib.md5(
            filters.model_dump_json().encode()
        ).hexdigest()[:8]

        cache_key = job_list_cache_key(skip // limit + 1, filters_hash)
        cached = await self._cache.get(cache_key)
        if cached:
            return cached

        docs, total = await self._job_repo.search_jobs(
            q=filters.q,
            location=filters.location,
            job_type=filters.job_type.value if filters.job_type else None,
            experience_level=filters.experience_level.value if filters.experience_level else None,
            salary_min=filters.salary_min,
            salary_max=filters.salary_max,
            skills=filters.skills,
            company_id=filters.company_id,
            is_remote=filters.is_remote,
            posted_within_days=filters.posted_within_days,
            skip=skip,
            limit=limit,
        )

        result = {"jobs": [serialize_doc(d) for d in docs], "total": total}
        await self._cache.set(cache_key, result, ttl=120)
        return result

    async def get_recommendations(self, user_id: str, limit: int = 10) -> List[dict]:
        """Recommend jobs based on candidate skills and location."""
        candidate = await self._candidate_repo.find_by_user_id(user_id)
        if not candidate:
            return []

        skills = [s["name"] for s in candidate.get("skills", [])]
        location = candidate.get("location", {}).get("city")

        docs, _ = await self._job_repo.get_recommended_jobs(skills, location, limit=limit)
        return [serialize_doc(d) for d in docs]

    async def update_job(
        self, job_id: str, recruiter_user_id: str, data: JobUpdateRequest
    ) -> dict:
        job = await self._job_repo.find_by_id(job_id)
        if not job:
            raise FileNotFoundError("Job not found.")

        recruiter = await self._recruiter_repo.find_by_user_id(recruiter_user_id)
        if not recruiter or str(recruiter["_id"]) != job.get("recruiter_id"):
            raise PermissionError("You do not have permission to edit this job.")

        update = data.model_dump(exclude_unset=True, exclude_none=True)
        if "location" in update and data.location:
            update["location"] = data.location.model_dump()
        if "job_type" in update and data.job_type:
            update["job_type"] = data.job_type.value
        if "experience_level" in update and data.experience_level:
            update["experience_level"] = data.experience_level.value
        if "status" in update and data.status:
            update["status"] = data.status.value

        await self._job_repo.update_by_id(job_id, update)

        # Invalidate cache
        await self._cache.delete(job_cache_key(job_id))
        return await self.get_job(job_id)

    async def delete_job(self, job_id: str, recruiter_user_id: str) -> bool:
        job = await self._job_repo.find_by_id(job_id)
        if not job:
            raise FileNotFoundError("Job not found.")
        recruiter = await self._recruiter_repo.find_by_user_id(recruiter_user_id)
        if not recruiter or str(recruiter["_id"]) != job.get("recruiter_id"):
            raise PermissionError("You do not have permission to delete this job.")

        await self._job_repo.update_by_id(job_id, {"status": JobStatus.CLOSED.value})
        await self._company_repo.increment_active_jobs(job.get("company_id", ""), -1)
        await self._cache.delete(job_cache_key(job_id))
        return True


# ─────────────────────────────────────────────────────────────────────────────
# Application Service
# ─────────────────────────────────────────────────────────────────────────────

class ApplicationService:
    """Business logic for job applications."""

    def __init__(self, db: AsyncIOMotorDatabase, redis: aioredis.Redis):
        self._app_repo = ApplicationRepository(db)
        self._job_repo = JobRepository(db)
        self._candidate_repo = CandidateRepository(db)
        self._notification_repo = NotificationRepository(db)

    async def apply(
        self,
        user_id: str,
        data: ApplicationCreateRequest,
    ) -> dict:
        """Apply to a job."""
        job = await self._job_repo.find_by_id(data.job_id)
        if not job or job.get("status") != "active":
            raise FileNotFoundError("Job is no longer available.")

        candidate = await self._candidate_repo.find_by_user_id(user_id)
        if not candidate:
            raise FileNotFoundError("Candidate profile not found.")

        candidate_id = str(candidate["_id"])

        if await self._app_repo.already_applied(candidate_id, data.job_id):
            raise ValueError("You have already applied to this job.")

        resume_url = candidate.get("resume_url") if data.use_profile_resume else None
        app_doc = new_application_document(
            job_id=data.job_id,
            candidate_id=candidate_id,
            user_id=user_id,
            resume_url=resume_url,
            cover_letter=data.cover_letter,
        )

        app_id = await self._app_repo.create(app_doc)

        # Update job application count
        await self._job_repo.increment_applications(data.job_id)

        # Notify recruiter
        notif = new_notification_document(
            user_id=job.get("recruiter_id", ""),
            notification_type=NotificationType.APPLICATION_UPDATE,
            title="New Application Received",
            message=f"A candidate applied to '{job['title']}'",
            action_url=f"/recruiter/applications/{app_id}",
            metadata={"job_id": data.job_id, "application_id": app_id},
        )
        await self._notification_repo.create(notif)

        created = await self._app_repo.find_by_id(app_id)
        return serialize_doc(created)

    async def update_status(
        self,
        application_id: str,
        recruiter_user_id: str,
        data: ApplicationStatusUpdateRequest,
    ) -> dict:
        """Recruiter updates application status."""
        application = await self._app_repo.find_by_id(application_id)
        if not application:
            raise FileNotFoundError("Application not found.")

        await self._app_repo.update_status(
            application_id,
            data.status.value,
            changed_by=recruiter_user_id,
            note=data.note,
        )

        # Additional fields for interview scheduling
        update_extras = {}
        if data.interview_scheduled_at:
            update_extras["interview_scheduled_at"] = data.interview_scheduled_at
        if data.interview_link:
            update_extras["interview_link"] = data.interview_link
        if update_extras:
            await self._app_repo.update_by_id(application_id, update_extras)

        # Notify candidate
        status_messages = {
            "shortlisted": "Congratulations! You have been shortlisted.",
            "interview_scheduled": "Your interview has been scheduled.",
            "offer_extended": "You have received an offer!",
            "rejected": "Your application was not selected this time.",
        }
        msg = status_messages.get(data.status.value, f"Your application status: {data.status.value}")
        job = await self._job_repo.find_by_id(application.get("job_id", ""))
        notif = new_notification_document(
            user_id=application.get("user_id", ""),
            notification_type=NotificationType.APPLICATION_UPDATE,
            title="Application Update",
            message=msg,
            action_url=f"/candidate/applications/{application_id}",
            metadata={"application_id": application_id},
        )
        await self._notification_repo.create(notif)

        updated = await self._app_repo.find_by_id(application_id)
        return serialize_doc(updated)

    async def withdraw_application(self, application_id: str, user_id: str) -> bool:
        """Candidate withdraws their application."""
        application = await self._app_repo.find_by_id(application_id)
        if not application:
            raise FileNotFoundError("Application not found.")
        if application.get("user_id") != user_id:
            raise PermissionError("You can only withdraw your own applications.")

        return await self._app_repo.update_status(
            application_id, "withdrawn", changed_by=user_id
        )

    async def get_candidate_applications(self, user_id: str, skip: int, limit: int):
        candidate = await self._candidate_repo.find_by_user_id(user_id)
        if not candidate:
            raise FileNotFoundError("Candidate profile not found.")
        docs, total = await self._app_repo.get_by_candidate(str(candidate["_id"]), skip, limit)
        return [serialize_doc(d) for d in docs], total

    async def get_job_applications(self, job_id: str, skip: int, limit: int):
        docs, total = await self._app_repo.get_by_job(job_id, skip, limit)
        return [serialize_doc(d) for d in docs], total


# ─────────────────────────────────────────────────────────────────────────────
# Notification Service
# ─────────────────────────────────────────────────────────────────────────────

class NotificationService:
    """Business logic for notifications."""

    def __init__(self, db: AsyncIOMotorDatabase, redis: aioredis.Redis):
        self._notif_repo = NotificationRepository(db)

    async def get_notifications(self, user_id: str, skip: int, limit: int):
        docs, total = await self._notif_repo.get_for_user(user_id, skip, limit)
        unread_count = await self._notif_repo.get_unread_count(user_id)
        return [serialize_doc(d) for d in docs], total, unread_count

    async def mark_read(self, notification_id: str, user_id: str) -> bool:
        return await self._notif_repo.mark_read(notification_id, user_id)

    async def mark_all_read(self, user_id: str) -> int:
        return await self._notif_repo.mark_all_read(user_id)


# ─────────────────────────────────────────────────────────────────────────────
# Admin Service
# ─────────────────────────────────────────────────────────────────────────────

class AdminService:
    """Business logic for admin operations."""

    def __init__(self, db: AsyncIOMotorDatabase, redis: aioredis.Redis):
        self._user_repo = UserRepository(db)
        self._company_repo = CompanyRepository(db)
        self._job_repo = JobRepository(db)
        self._app_repo = ApplicationRepository(db)
        self._candidate_repo = CandidateRepository(db)
        self._recruiter_repo = RecruiterRepository(db)

    async def get_dashboard_stats(self) -> dict:
        """Aggregate platform statistics."""
        from datetime import date
        today_start = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        )

        return {
            "total_users": await self._user_repo.count({}),
            "total_candidates": await self._user_repo.count({"role": "candidate"}),
            "total_recruiters": await self._user_repo.count({"role": "recruiter"}),
            "total_companies": await self._company_repo.count({}),
            "total_jobs": await self._job_repo.count({}),
            "total_applications": await self._app_repo.count({}),
            "active_jobs": await self._job_repo.count({"status": "active"}),
            "pending_company_verifications": await self._company_repo.count(
                {"verification_status": "pending"}
            ),
            "new_users_today": await self._user_repo.count(
                {"created_at": {"$gte": today_start}}
            ),
            "new_jobs_today": await self._job_repo.count(
                {"created_at": {"$gte": today_start}}
            ),
        }

    async def verify_company(
        self, company_id: str, action: str, reason: str | None = None
    ) -> dict:
        if action not in ("approve", "reject"):
            raise ValueError("Action must be 'approve' or 'reject'.")
        status = "verified" if action == "approve" else "rejected"
        await self._company_repo.verify_company(company_id, status, reason)
        return await self._company_repo.find_by_id(company_id)

    async def update_user_status(self, user_id: str, new_status: str) -> dict:
        await self._user_repo.update_by_id(user_id, {"status": new_status})
        user = await self._user_repo.find_by_id(user_id, projection={"hashed_password": 0})
        return serialize_doc(user)

    async def get_users(self, role: str | None, status: str | None, skip: int, limit: int):
        docs, total = await self._user_repo.get_users_paginated(role, status, skip, limit)
        return [serialize_doc(d) for d in docs], total

    async def moderate_job(self, job_id: str, new_status: str) -> dict:
        await self._job_repo.update_by_id(job_id, {"status": new_status})
        job = await self._job_repo.find_by_id(job_id)
        return serialize_doc(job)
