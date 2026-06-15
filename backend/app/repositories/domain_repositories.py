"""
Domain Repositories
=====================
Candidate, Company, Recruiter, Job, Application, Notification repositories.
Each extends BaseRepository with domain-specific query methods.
"""
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Tuple
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.repositories.base_repository import BaseRepository, to_object_id


# ─────────────────────────────────────────────────────────────────────────────
# Candidate Repository
# ─────────────────────────────────────────────────────────────────────────────

class CandidateRepository(BaseRepository):
    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db, "candidates")

    async def find_by_user_id(self, user_id: str) -> Optional[dict]:
        return await self.find_one({"user_id": user_id})

    async def save_job(self, candidate_id: str, job_id: str) -> bool:
        """Add a job to the candidate's saved list (idempotent)."""
        result = await self._collection.update_one(
            {"_id": to_object_id(candidate_id), "saved_jobs": {"$ne": job_id}},
            {
                "$push": {"saved_jobs": job_id},
                "$set": {"updated_at": datetime.now(timezone.utc)},
            },
        )
        return result.modified_count > 0

    async def unsave_job(self, candidate_id: str, job_id: str) -> bool:
        """Remove a job from the candidate's saved list."""
        return await self.pull_from_array(candidate_id, "saved_jobs", job_id)

    async def search_candidates(
        self,
        skills: List[str] | None = None,
        location: str | None = None,
        min_exp: float | None = None,
        max_exp: float | None = None,
        notice_period: str | None = None,
        is_actively_looking: bool | None = None,
        keyword: str | None = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[dict], int]:
        """Recruiter-facing candidate search with filters."""
        filter_dict: dict = {}

        if skills:
            filter_dict["skills.name"] = {"$in": [s.lower() for s in skills]}
        if location:
            filter_dict["$or"] = [
                {"location.city": {"$regex": location, "$options": "i"}},
                {"location.state": {"$regex": location, "$options": "i"}},
            ]
        if min_exp is not None:
            filter_dict["total_experience_years"] = {"$gte": min_exp}
        if max_exp is not None:
            filter_dict.setdefault("total_experience_years", {})["$lte"] = max_exp
        if notice_period:
            filter_dict["notice_period"] = notice_period
        if is_actively_looking is not None:
            filter_dict["is_actively_looking"] = is_actively_looking

        return await self.find_many(
            filter_dict,
            skip=skip,
            limit=limit,
            sort_field="profile_completion",
            sort_direction=-1,
        )

    async def update_profile_completion(self, candidate_id: str, score: int) -> bool:
        return await self.update_by_id(candidate_id, {"profile_completion": score})

    async def update_resume(self, candidate_id: str, url: str, filename: str) -> bool:
        return await self.update_by_id(candidate_id, {
            "resume_url": url,
            "resume_filename": filename,
            "resume_parsed_at": None,
        })


# ─────────────────────────────────────────────────────────────────────────────
# Company Repository
# ─────────────────────────────────────────────────────────────────────────────

class CompanyRepository(BaseRepository):
    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db, "companies")

    async def find_by_slug(self, slug: str) -> Optional[dict]:
        return await self.find_one({"slug": slug})

    async def find_by_recruiter(self, recruiter_id: str) -> Optional[dict]:
        return await self.find_one({"recruiter_id": recruiter_id})

    async def get_pending_verifications(self, skip: int = 0, limit: int = 20):
        return await self.find_many(
            {"verification_status": "pending"}, skip=skip, limit=limit
        )

    async def verify_company(self, company_id: str, status: str, reason: str | None = None) -> bool:
        update = {
            "verification_status": status,
            "verified_at": datetime.now(timezone.utc) if status == "verified" else None,
        }
        if reason:
            update["rejection_reason"] = reason
        return await self.update_by_id(company_id, update)

    async def increment_active_jobs(self, company_id: str, amount: int = 1) -> bool:
        return await self._collection.update_one(
            {"_id": to_object_id(company_id)},
            {
                "$inc": {"active_jobs_count": amount, "total_jobs_posted": max(amount, 0)},
                "$set": {"updated_at": datetime.now(timezone.utc)},
            },
        )


# ─────────────────────────────────────────────────────────────────────────────
# Recruiter Repository
# ─────────────────────────────────────────────────────────────────────────────

class RecruiterRepository(BaseRepository):
    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db, "recruiters")

    async def find_by_user_id(self, user_id: str) -> Optional[dict]:
        return await self.find_one({"user_id": user_id})

    async def assign_company(self, recruiter_id: str, company_id: str) -> bool:
        return await self.update_by_id(recruiter_id, {"company_id": company_id})

    async def increment_jobs_posted(self, recruiter_id: str) -> bool:
        return await self.increment_field(recruiter_id, "jobs_posted_count")


# ─────────────────────────────────────────────────────────────────────────────
# Job Repository
# ─────────────────────────────────────────────────────────────────────────────

class JobRepository(BaseRepository):
    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db, "jobs")

    async def search_jobs(
        self,
        q: str | None = None,
        location: str | None = None,
        job_type: str | None = None,
        experience_level: str | None = None,
        salary_min: int | None = None,
        salary_max: int | None = None,
        skills: List[str] | None = None,
        company_id: str | None = None,
        is_remote: bool | None = None,
        posted_within_days: int | None = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[dict], int]:
        """Full-text + filter based job search."""
        filter_dict: dict = {"status": "active"}

        if q:
            filter_dict["$text"] = {"$search": q}
        if location:
            filter_dict["$or"] = [
                {"location.city": {"$regex": location, "$options": "i"}},
                {"location.state": {"$regex": location, "$options": "i"}},
            ]
        if is_remote is True:
            filter_dict["location.is_remote"] = True
        if job_type:
            filter_dict["job_type"] = job_type
        if experience_level:
            filter_dict["experience_level"] = experience_level
        if salary_min is not None:
            filter_dict["salary_max"] = {"$gte": salary_min}
        if salary_max is not None:
            filter_dict["salary_min"] = {"$lte": salary_max}
        if skills:
            filter_dict["skills_required"] = {"$in": skills}
        if company_id:
            filter_dict["company_id"] = company_id
        if posted_within_days:
            since = datetime.now(timezone.utc) - timedelta(days=posted_within_days)
            filter_dict["created_at"] = {"$gte": since}

        sort_field = "created_at"
        sort_dir = -1

        return await self.find_many(
            filter_dict, skip=skip, limit=limit,
            sort_field=sort_field, sort_direction=sort_dir,
        )

    async def get_recommended_jobs(
        self, skills: List[str], location: str | None, skip: int = 0, limit: int = 10
    ) -> Tuple[List[dict], int]:
        """Simple recommendation: jobs matching candidate skills."""
        filter_dict = {
            "status": "active",
            "skills_required": {"$in": skills},
        }
        if location:
            filter_dict["$or"] = [
                {"location.city": {"$regex": location, "$options": "i"}},
                {"location.is_remote": True},
            ]
        return await self.find_many(filter_dict, skip=skip, limit=limit)

    async def increment_views(self, job_id: str) -> None:
        await self.increment_field(job_id, "views_count")

    async def increment_applications(self, job_id: str) -> None:
        await self.increment_field(job_id, "applications_count")

    async def get_by_recruiter(self, recruiter_id: str, skip: int = 0, limit: int = 20):
        return await self.find_many({"recruiter_id": recruiter_id}, skip=skip, limit=limit)


# ─────────────────────────────────────────────────────────────────────────────
# Application Repository
# ─────────────────────────────────────────────────────────────────────────────

class ApplicationRepository(BaseRepository):
    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db, "applications")

    async def find_by_candidate_and_job(self, candidate_id: str, job_id: str) -> Optional[dict]:
        return await self.find_one({"candidate_id": candidate_id, "job_id": job_id})

    async def already_applied(self, candidate_id: str, job_id: str) -> bool:
        return await self.exists({"candidate_id": candidate_id, "job_id": job_id})

    async def get_by_candidate(self, candidate_id: str, skip: int = 0, limit: int = 20):
        return await self.find_many({"candidate_id": candidate_id}, skip=skip, limit=limit)

    async def get_by_job(self, job_id: str, skip: int = 0, limit: int = 20):
        return await self.find_many({"job_id": job_id}, skip=skip, limit=limit)

    async def update_status(
        self,
        application_id: str,
        new_status: str,
        changed_by: str,
        note: str | None = None,
    ) -> bool:
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        status_entry = {"status": new_status, "changed_at": now, "changed_by": changed_by, "note": note}

        result = await self._collection.update_one(
            {"_id": to_object_id(application_id)},
            {
                "$set": {"status": new_status, "updated_at": now},
                "$push": {"status_history": status_entry},
            },
        )
        return result.modified_count > 0

    async def shortlist(self, application_id: str, is_shortlisted: bool) -> bool:
        return await self.update_by_id(application_id, {"is_shortlisted": is_shortlisted})


# ─────────────────────────────────────────────────────────────────────────────
# Notification Repository
# ─────────────────────────────────────────────────────────────────────────────

class NotificationRepository(BaseRepository):
    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db, "notifications")

    async def get_for_user(self, user_id: str, skip: int = 0, limit: int = 20):
        return await self.find_many(
            {"user_id": user_id}, skip=skip, limit=limit,
            sort_field="created_at", sort_direction=-1,
        )

    async def get_unread_count(self, user_id: str) -> int:
        return await self.count({"user_id": user_id, "is_read": False})

    async def mark_read(self, notification_id: str, user_id: str) -> bool:
        now = datetime.now(timezone.utc)
        result = await self._collection.update_one(
            {"_id": to_object_id(notification_id), "user_id": user_id},
            {"$set": {"is_read": True, "read_at": now}},
        )
        return result.modified_count > 0

    async def mark_all_read(self, user_id: str) -> int:
        now = datetime.now(timezone.utc)
        result = await self._collection.update_many(
            {"user_id": user_id, "is_read": False},
            {"$set": {"is_read": True, "read_at": now}},
        )
        return result.modified_count
