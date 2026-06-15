"""Repositories package."""
from app.repositories.base_repository import BaseRepository, to_object_id
from app.repositories.user_repository import UserRepository
from app.repositories.domain_repositories import (
    CandidateRepository,
    CompanyRepository,
    RecruiterRepository,
    JobRepository,
    ApplicationRepository,
    NotificationRepository,
)

__all__ = [
    "BaseRepository", "to_object_id",
    "UserRepository",
    "CandidateRepository",
    "CompanyRepository",
    "RecruiterRepository",
    "JobRepository",
    "ApplicationRepository",
    "NotificationRepository",
]
