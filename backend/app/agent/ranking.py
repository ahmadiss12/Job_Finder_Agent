from __future__ import annotations

import hashlib

from app.agent.types import JobPost
from app.db.models import Preferences


def contains_any(text: str, keywords: list[str]) -> bool:
    return any(keyword.lower() in text for keyword in keywords)


def count_matches(text: str, keywords: list[str]) -> int:
    return sum(1 for keyword in keywords if keyword.lower() in text)


def relevant_words(text: str) -> list[str]:
    words = []

    for word in text.lower().replace("-", " ").replace("/", " ").split():
        cleaned_word = "".join(character for character in word if character.isalnum())

        if len(cleaned_word) >= 2:
            words.append(cleaned_word)

    return words


def title_matches(job_title: str, target_titles: list[str]) -> bool:
    job_words = set(relevant_words(job_title))

    for target_title in target_titles:
        target_words = relevant_words(target_title)
        matching_words = [word for word in target_words if word in job_words]

        if len(matching_words) >= 2:
            return True

    return False


def score_job(job: JobPost, preferences: Preferences) -> tuple[int, list[str], bool]:
    """Returns (keyword_score, reasons, rejected). A rejected job stays at 0 no
    matter how semantically similar it is — avoid keywords are a hard veto."""
    score = 0
    reasons: list[str] = []
    text = job.searchable_text

    if contains_any(text, preferences.avoid_keywords):
        return 0, ["Rejected because it contains an avoid keyword."], True

    if title_matches(job.title, preferences.titles):
        score += 30
        reasons.append("The job title is close to your target roles.")

    if contains_any(job.location.lower(), [location.lower() for location in preferences.locations]):
        score += 20
        reasons.append("The location matches your preference.")

    required_skill_matches = count_matches(text, preferences.required_skills)
    if required_skill_matches:
        score += required_skill_matches * 15
        reasons.append(f"It matches {required_skill_matches} required skill(s).")

    nice_skill_matches = count_matches(text, preferences.nice_to_have_skills)
    if nice_skill_matches:
        score += nice_skill_matches * 5
        reasons.append(f"It matches {nice_skill_matches} nice-to-have skill(s).")

    return min(score, 100), reasons, False


KEYWORD_WEIGHT = 0.6
SEMANTIC_WEIGHT = 0.4


def blend_scores(keyword_score: int, semantic_relevance: float | None) -> int:
    """semantic_relevance is the rescaled 0..1 value from semantic.rescale_cosine.
    When embeddings are unavailable the keyword score stands alone, so the agent
    still works without a Gemini key."""
    if semantic_relevance is None:
        return keyword_score

    return round(keyword_score * KEYWORD_WEIGHT + semantic_relevance * 100 * SEMANTIC_WEIGHT)


def build_job_key(job: JobPost) -> str:
    identity = job.apply_url.strip().lower().rstrip("/")

    if not identity:
        identity = f"{job.company}|{job.title}|{job.location}".lower()

    return hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
