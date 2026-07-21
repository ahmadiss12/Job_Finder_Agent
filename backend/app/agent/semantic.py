from __future__ import annotations

from app.agent.types import JobPost
from app.db.models import Preferences

# Cosine similarity between unrelated English texts sits around 0.4 with Gemini
# embeddings, not 0 — rescale so "unrelated" maps to 0 and "near-identical" to 1.
COSINE_FLOOR = 0.40
COSINE_CEILING = 0.85


def build_job_document(post: JobPost) -> str:
    """The text that represents a job in embedding space."""
    requirements = ", ".join(post.requirements) if post.requirements else ""
    parts = [
        f"Job title: {post.title}",
        f"Company: {post.company}",
        f"Location: {post.location}",
        f"Requirements: {requirements}" if requirements else "",
        f"Description: {post.description}",
    ]
    return "\n".join(part for part in parts if part)


def build_preference_profile(preferences: Preferences) -> str:
    """The text that represents what the user is looking for. Embedded with the
    RETRIEVAL_QUERY task type, jobs with RETRIEVAL_DOCUMENT — Gemini optimizes the
    pair for asymmetric search."""
    parts = [
        "Looking for roles such as: " + ", ".join(preferences.titles) if preferences.titles else "",
        "Preferred locations: " + ", ".join(preferences.locations) if preferences.locations else "",
        "Must involve: " + ", ".join(preferences.required_skills) if preferences.required_skills else "",
        "Nice to have: " + ", ".join(preferences.nice_to_have_skills)
        if preferences.nice_to_have_skills
        else "",
    ]
    return "\n".join(part for part in parts if part) or "Any job"


def rescale_cosine(cosine: float) -> float:
    """Map raw cosine similarity onto a 0..1 relevance scale."""
    scaled = (cosine - COSINE_FLOOR) / (COSINE_CEILING - COSINE_FLOOR)
    return max(0.0, min(1.0, scaled))
