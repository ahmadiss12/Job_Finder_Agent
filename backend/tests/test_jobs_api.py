from __future__ import annotations

import pytest


def test_jobs_filters_by_keyword_and_min_score(client, auth_headers, set_default_preferences, mock_agent_pipeline, fake_job):
    headers, _ = auth_headers
    set_default_preferences(headers)
    mock_agent_pipeline([fake_job])
    client.post("/runs", headers=headers)

    hits = client.get("/jobs?q=python&min_score=50", headers=headers).json()
    assert len(hits) == 1

    none = client.get("/jobs?q=golang", headers=headers).json()
    assert none == []


def test_semantic_search_ranks_by_meaning(client, auth_headers, set_default_preferences, mock_agent_pipeline, fake_job, unit_vector, monkeypatch):
    headers, _ = auth_headers
    set_default_preferences(headers)
    mock_agent_pipeline([fake_job])
    client.post("/runs", headers=headers)

    monkeypatch.setattr("app.api.routes.jobs.embed_query", lambda text: list(unit_vector))
    results = client.get("/jobs/search?query=python backend role", headers=headers).json()
    assert len(results) == 1
    assert results[0]["job"]["title"] == fake_job.title
    assert results[0]["similarity"] == pytest.approx(1.0)
    assert results[0]["final_score"] == 91  # the same match scored by the earlier run


def test_semantic_search_returns_503_when_embeddings_unavailable(client, auth_headers, monkeypatch):
    from app.agent.embeddings import EmbeddingUnavailable

    headers, _ = auth_headers

    def _boom(text):
        raise EmbeddingUnavailable("no key configured")

    monkeypatch.setattr("app.api.routes.jobs.embed_query", _boom)
    response = client.get("/jobs/search?query=anything", headers=headers)
    assert response.status_code == 503
