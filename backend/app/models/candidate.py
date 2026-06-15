"""
Candidate MongoDB Document Model
==================================
Stores the full candidate profile, linked to users collection via user_id.

Collections:
  - candidates       → full profile (1:1 with users where role=candidate)
  - candidate_skills → skill tags (embedded in candidate doc)
  - candidate_education, candidate_experience → embedded arrays

Profile Completion Score:
  Fields tracked for % calculation:
    profile_picture (10%), headline (5%), bio (5%), location (5%),
    skills ≥3 (15%), education ≥1 (10%), experience ≥1 (10%),
    resume_url (20%), phone (5%), social_links (5%), certifications (5%), projects (5%)
"""
from datetime import datetime, timezone
from enum import Enum


class EmploymentType(str, Enum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    FREELANCE = "freelance"
    INTERNSHIP = "internship"


class NoticePeriod(str, Enum):
    IMMEDIATE = "immediate"
    FIFTEEN_DAYS = "15_days"
    ONE_MONTH = "1_month"
    TWO_MONTHS = "2_months"
    THREE_MONTHS = "3_months"
    MORE_THAN_THREE = "more_than_3_months"


PROFILE_COMPLETION_WEIGHTS = {
    "profile_picture_url": 10,
    "headline": 5,
    "bio": 5,
    "location": 5,
    "skills": 15,        # requires ≥ 3 skills
    "education": 10,     # requires ≥ 1 entry
    "experience": 10,    # requires ≥ 1 entry
    "resume_url": 20,
    "phone": 5,
    "social_links": 5,
    "certifications": 5,
    "projects": 5,
}


def new_candidate_document(user_id: str) -> dict:
    """Build an empty candidate profile document linked to a user."""
    now = datetime.now(timezone.utc)
    return {
        "user_id": user_id,
        "headline": None,
        "bio": None,
        "date_of_birth": None,
        "gender": None,
        "location": {
            "city": None,
            "state": None,
            "country": "India",
            "pincode": None,
        },
        "total_experience_years": 0.0,
        "current_salary": None,
        "expected_salary": None,
        "salary_currency": "INR",
        "notice_period": NoticePeriod.IMMEDIATE.value,
        "is_actively_looking": True,
        "preferred_employment_types": [EmploymentType.FULL_TIME.value],
        "preferred_locations": [],
        "skills": [],           # [{ "name": "Python", "level": "expert", "years": 3 }]
        "education": [],        # [{ degree, institution, field, start_year, end_year, grade }]
        "experience": [],       # [{ title, company, type, location, start_date, end_date, description, is_current }]
        "certifications": [],   # [{ name, issuer, issue_date, expiry_date, credential_id, url }]
        "projects": [],         # [{ name, description, tech_stack, url, start_date, end_date }]
        "languages": [],        # [{ name, proficiency }]
        "social_links": {
            "linkedin": None,
            "github": None,
            "portfolio": None,
            "twitter": None,
        },
        "resume_url": None,
        "resume_filename": None,
        "resume_parsed_at": None,
        "profile_completion": 0,
        "saved_jobs": [],
        "created_at": now,
        "updated_at": now,
    }


def calculate_profile_completion(candidate: dict) -> int:
    """
    Calculate profile completion percentage.
    Returns an integer from 0 to 100.
    """
    score = 0

    if candidate.get("profile_picture_url"):
        score += PROFILE_COMPLETION_WEIGHTS["profile_picture_url"]
    if candidate.get("headline"):
        score += PROFILE_COMPLETION_WEIGHTS["headline"]
    if candidate.get("bio"):
        score += PROFILE_COMPLETION_WEIGHTS["bio"]
    if candidate.get("location", {}).get("city"):
        score += PROFILE_COMPLETION_WEIGHTS["location"]
    if len(candidate.get("skills", [])) >= 3:
        score += PROFILE_COMPLETION_WEIGHTS["skills"]
    if len(candidate.get("education", [])) >= 1:
        score += PROFILE_COMPLETION_WEIGHTS["education"]
    if len(candidate.get("experience", [])) >= 1:
        score += PROFILE_COMPLETION_WEIGHTS["experience"]
    if candidate.get("resume_url"):
        score += PROFILE_COMPLETION_WEIGHTS["resume_url"]
    if candidate.get("social_links", {}).get("linkedin") or \
       candidate.get("social_links", {}).get("github"):
        score += PROFILE_COMPLETION_WEIGHTS["social_links"]
    if len(candidate.get("certifications", [])) >= 1:
        score += PROFILE_COMPLETION_WEIGHTS["certifications"]
    if len(candidate.get("projects", [])) >= 1:
        score += PROFILE_COMPLETION_WEIGHTS["projects"]

    # Phone is on the user document — checked via user data
    return min(score, 100)


def serialize_candidate(doc: dict) -> dict:
    """Convert MongoDB candidate document to API-safe dict."""
    if not doc:
        return {}
    result = dict(doc)
    result["id"] = str(doc["_id"])
    result.pop("_id", None)
    return result
