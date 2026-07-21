from __future__ import annotations

import pytest

from app.agent import semantic
from app.agent.types import JobPost
from app.db.models import Preferences


def test_rescale_cosine_below_floor_clamps_to_zero():
    assert semantic.rescale_cosine(0.10) == 0.0


def test_rescale_cosine_at_floor_is_zero():
    assert semantic.rescale_cosine(semantic.COSINE_FLOOR) == 0.0


def test_rescale_cosine_at_ceiling_is_one():
    assert semantic.rescale_cosine(semantic.COSINE_CEILING) == 1.0


def test_rescale_cosine_above_ceiling_clamps_to_one():
    assert semantic.rescale_cosine(0.99) == 1.0


def test_rescale_cosine_midpoint():
    midpoint = (semantic.COSINE_FLOOR + semantic.COSINE_CEILING) / 2
    assert semantic.rescale_cosine(midpoint) == pytest.approx(0.5)


def test_build_job_document_includes_key_fields():
    job = JobPost(
        title="Junior Python Developer",
        company="Acme",
        location="Remote",
        description="Build APIs.",
        apply_url="https://example.com/1",
        source="example.com",
        requirements=["Python", "SQL"],
    )
    doc = semantic.build_job_document(job)
    assert "Junior Python Developer" in doc
    assert "Acme" in doc
    assert "Python, SQL" in doc
    assert "Build APIs." in doc


def test_build_preference_profile_handles_empty_preferences():
    prefs = Preferences(
        titles=[], locations=[], required_skills=[], nice_to_have_skills=[],
        avoid_keywords=[], search_queries=[], seed_urls=[],
    )
    assert semantic.build_preference_profile(prefs) == "Any job"


def test_build_preference_profile_includes_titles_and_skills():
    prefs = Preferences(
        titles=["Junior Python Developer"],
        locations=["Remote"],
        required_skills=["python"],
        nice_to_have_skills=["fastapi"],
        avoid_keywords=[],
        search_queries=[],
        seed_urls=[],
    )
    profile = semantic.build_preference_profile(prefs)
    assert "Junior Python Developer" in profile
    assert "python" in profile
    assert "fastapi" in profile
