from __future__ import annotations

import logging

from google.genai import types as genai_types

from app.agent import semantic
from app.agent.embeddings import EmbeddingUnavailable, get_client
from app.agent.types import JobPost
from app.core.config import settings
from app.db.models import Preferences

logger = logging.getLogger(__name__)


class GenerationUnavailable(RuntimeError):
    """Raised when a match explanation can't be produced (no key, quota, network,
    or an empty/blocked response). Callers keep the deterministic template reasons
    and never fail the run — the exact resilience contract EmbeddingUnavailable
    already established for the retrieval half of the pipeline."""


def build_prompt(post: JobPost, preferences: Preferences) -> str:
    """Grounded strictly in the same retrieved text that produced the embeddings —
    `build_job_document` and `build_preference_profile` reused as-is — so generation
    and retrieval point at identical source material. That shared grounding is what
    makes this RAG rather than an unrelated LLM call bolted on beside a retrieval
    system. The one hard instruction is: invent nothing not given."""
    job_facts = semantic.build_job_document(post)
    candidate_profile = semantic.build_preference_profile(preferences)

    return (
        "You explain job matches for a job-search assistant.\n\n"
        f"JOB (retrieved facts):\n{job_facts}\n\n"
        f"CANDIDATE is looking for:\n{candidate_profile}\n\n"
        "In ONE sentence, explain specifically why this job fits — or only partially "
        "fits — the candidate, using ONLY the facts above. Do not invent any skill, "
        "requirement, company detail, or location that is not stated. Do not mention "
        "scores, numbers, or that you are an AI."
    )


def _build_config() -> genai_types.GenerateContentConfig:
    """A tightly-scoped config: low temperature for grounded, repeatable output, and
    a small token budget because we want exactly one sentence. Thinking is disabled
    on the 2.5 flash models so the whole token budget goes to the answer instead of
    being silently consumed by reasoning tokens (which would return empty text)."""
    kwargs: dict = {
        "temperature": 0.2,
        "max_output_tokens": settings.generation_max_output_tokens,
    }

    thinking_config = getattr(genai_types, "ThinkingConfig", None)
    if thinking_config is not None:
        # Only supported on 2.5-family models; harmless to omit on others.
        kwargs["thinking_config"] = thinking_config(thinking_budget=0)

    return genai_types.GenerateContentConfig(**kwargs)


def generate_match_explanation(post: JobPost, preferences: Preferences) -> str:
    """Ask Gemini for one grounded sentence about why `post` fits `preferences`.

    Reuses the client already built in embeddings.py — this is the *generation* call
    (`generate_content`) on the same SDK the *embedding* call uses (`embed_content`),
    not a new dependency or a new key. Any failure raises GenerationUnavailable so
    the caller degrades to the deterministic reasons; it never fails the run."""
    try:
        client = get_client()
    except EmbeddingUnavailable as error:
        raise GenerationUnavailable(str(error)) from error

    prompt = build_prompt(post, preferences)

    try:
        response = client.models.generate_content(
            model=settings.generation_model,
            contents=prompt,
            config=_build_config(),
        )
    except Exception as error:
        raise GenerationUnavailable(f"Gemini generation request failed: {error}") from error

    text = (response.text or "").strip()
    if not text:
        raise GenerationUnavailable("Gemini returned an empty generation.")

    return text
