from __future__ import annotations

import pytest

from app.agent import ranking
from app.agent.types import JobPost
from app.db.models import Preferences


def make_preferences(**overrides) -> Preferences:
    defaults = dict(
        titles=["Junior Python Developer"],
        locations=["Remote"],
        required_skills=["python", "sql"],
        nice_to_have_skills=["fastapi"],
        avoid_keywords=["senior"],
        search_queries=[],
        seed_urls=[],
        minimum_score=50,
    )
    defaults.update(overrides)
    return Preferences(**defaults)


def make_job(**overrides) -> JobPost:
    defaults = dict(
        title="Junior Python Developer",
        company="Acme",
        location="Remote",
        description="Build APIs with Python and SQL.",
        apply_url="https://example.com/jobs/1",
        source="example.com",
    )
    defaults.update(overrides)
    return JobPost(**defaults)


def test_avoid_keyword_vetoes_regardless_of_fit():
    job = make_job(title="Senior Python Developer", description="python sql fastapi")
    score, reasons, rejected = ranking.score_job(job, make_preferences())
    assert rejected is True
    assert score == 0
    assert "avoid keyword" in reasons[0]


def test_title_match_alone_adds_30():
    job = make_job(description="")
    prefs = make_preferences(required_skills=[], nice_to_have_skills=[], locations=[])
    score, reasons, rejected = ranking.score_job(job, prefs)
    assert rejected is False
    assert score == 30
    assert any("target roles" in r for r in reasons)


def test_location_match_alone_adds_20():
    job = make_job(title="Something Else", description="")
    prefs = make_preferences(titles=["Totally Different Role"], required_skills=[], nice_to_have_skills=[])
    score, reasons, rejected = ranking.score_job(job, prefs)
    assert score == 20
    assert any("location" in r for r in reasons)


def test_required_skills_scale_by_match_count():
    job = make_job(title="X", description="python sql apis")
    prefs = make_preferences(titles=[], locations=[], required_skills=["python", "sql", "api"], nice_to_have_skills=[])
    score, _, _ = ranking.score_job(job, prefs)
    assert score == 45  # 3 matches * 15


def test_score_caps_at_100():
    job = make_job(description="python sql api fastapi automation ai llm")
    prefs = make_preferences(
        titles=["Junior Python Developer"],
        locations=["Remote"],
        required_skills=["python", "sql", "api"] * 3,
        nice_to_have_skills=["fastapi", "automation", "ai", "llm"],
    )
    score, _, _ = ranking.score_job(job, prefs)
    assert score == 100


@pytest.mark.parametrize(
    "target_title,job_title,expected",
    [
        ("Junior Python Developer", "Junior Python Developer", True),
        ("Junior Python Developer", "Senior Java Architect", False),
        ("Junior Python Developer", "Python Developer (Junior)", True),
        ("Backend Developer", "Frontend Designer", False),
    ],
)
def test_title_matches_requires_two_shared_words(target_title, job_title, expected):
    assert ranking.title_matches(job_title, [target_title]) is expected


def test_blend_scores_keyword_only_without_semantic():
    assert ranking.blend_scores(80, None) == 80


def test_blend_scores_blends_60_40():
    # keyword=100, semantic relevance=0.5 -> 0.6*100 + 0.4*50 = 80
    assert ranking.blend_scores(100, 0.5) == 80


def test_build_job_key_stable_for_equivalent_urls():
    job_a = make_job(apply_url="https://example.com/jobs/1")
    job_b = make_job(apply_url="https://example.com/jobs/1/")  # trailing slash
    assert ranking.build_job_key(job_a) == ranking.build_job_key(job_b)


def test_build_job_key_differs_for_different_urls():
    job_a = make_job(apply_url="https://example.com/jobs/1")
    job_b = make_job(apply_url="https://example.com/jobs/2")
    assert ranking.build_job_key(job_a) != ranking.build_job_key(job_b)


def test_build_job_key_falls_back_to_identity_without_url():
    job = make_job(apply_url="", company="Acme", title="Dev", location="Remote")
    key = ranking.build_job_key(job)
    assert len(key) == 16
