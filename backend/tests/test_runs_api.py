from __future__ import annotations

from app.core.security import create_access_token


def test_trigger_run_scrapes_scores_and_completes(client, auth_headers, set_default_preferences, mock_agent_pipeline, fake_job):
    headers, _ = auth_headers
    set_default_preferences(headers)
    mock_agent_pipeline([fake_job])

    trigger = client.post("/runs", headers=headers)
    assert trigger.status_code == 202
    run_id = trigger.json()["id"]

    detail = client.get(f"/runs/{run_id}", headers=headers).json()
    assert detail["status"] == "success"
    assert detail["scraped_count"] == 1
    assert detail["new_count"] == 1
    assert detail["matched_count"] == 1
    assert len(detail["matches"]) == 1

    match = detail["matches"][0]
    assert match["job"]["title"] == fake_job.title
    # title(+30) + location(+20) + 2 required skills(+30) + 1 nice-to-have(+5) = 85
    assert match["keyword_score"] == 85
    # embeddings mocked to an identical unit vector on both sides -> cosine 1.0
    assert match["semantic_score"] == 1.0
    # 0.6*85 + 0.4*100 = 91
    assert match["final_score"] == 91


def test_rerun_does_not_duplicate_jobs(client, auth_headers, set_default_preferences, mock_agent_pipeline, fake_job):
    headers, _ = auth_headers
    set_default_preferences(headers)
    mock_agent_pipeline([fake_job])

    first = client.post("/runs", headers=headers).json()
    client.get(f"/runs/{first['id']}", headers=headers)  # wait for completion via read

    second = client.post("/runs", headers=headers).json()
    second_detail = client.get(f"/runs/{second['id']}", headers=headers).json()
    assert second_detail["status"] == "success"
    assert second_detail["scraped_count"] == 1
    assert second_detail["new_count"] == 0
    assert second_detail["matched_count"] == 0


def test_trigger_run_conflicts_while_one_in_progress(client, auth_headers):
    headers, user = auth_headers
    from app.db.models import Run
    from app.db.session import SessionLocal

    db = SessionLocal()
    db.add(Run(user_id=user.id, status="running", triggered_by="manual"))
    db.commit()
    db.close()

    response = client.post("/runs", headers=headers)
    assert response.status_code == 409


def test_avoid_keyword_vetoes_job_end_to_end(client, auth_headers, set_default_preferences, mock_agent_pipeline):
    from app.agent.types import JobPost

    headers, _ = auth_headers
    set_default_preferences(headers)  # avoid_keywords includes "senior"
    senior_job = JobPost(
        title="Senior Python Developer",
        company="Acme",
        location="Remote",
        description="python sql fastapi",
        apply_url="https://example.com/jobs/senior",
        source="example.com",
    )
    mock_agent_pipeline([senior_job])

    run = client.post("/runs", headers=headers).json()
    detail = client.get(f"/runs/{run['id']}", headers=headers).json()
    assert detail["matched_count"] == 0

    all_jobs = client.get("/jobs?min_score=0", headers=headers).json()
    assert all_jobs[0]["final_score"] == 0
    assert "avoid keyword" in all_jobs[0]["reasons"][0]


def test_embedding_outage_degrades_to_keyword_only(client, auth_headers, set_default_preferences, monkeypatch, fake_job):
    from app.agent.embeddings import EmbeddingUnavailable
    from app.agent.types import SearchResult

    headers, _ = auth_headers
    set_default_preferences(headers)

    monkeypatch.setattr(
        "app.agent.runner.search_web",
        lambda query, max_results=3: [SearchResult(title="fake", url=fake_job.apply_url, snippet="")],
    )
    monkeypatch.setattr("app.agent.runner.scrape_jobs_from_page", lambda url, **kw: [fake_job])

    def _boom(text):
        raise EmbeddingUnavailable("no key configured")

    monkeypatch.setattr("app.agent.runner.embed_query", _boom)

    run = client.post("/runs", headers=headers).json()
    detail = client.get(f"/runs/{run['id']}", headers=headers).json()

    assert detail["status"] == "success"  # a Gemini outage must not fail the run
    match = detail["matches"][0]
    assert match["semantic_score"] == 0.0
    assert match["final_score"] == match["keyword_score"]


def test_generation_writes_ai_summary(client, auth_headers, set_default_preferences, mock_agent_pipeline, fake_job):
    """Happy path: a matched job gets a model-written summary that is persisted and
    is distinct from the deterministic template reasons."""
    headers, _ = auth_headers
    set_default_preferences(headers)
    mock_agent_pipeline([fake_job])

    run = client.post("/runs", headers=headers).json()
    detail = client.get(f"/runs/{run['id']}", headers=headers).json()
    assert detail["status"] == "success"

    match = detail["matches"][0]
    assert match["ai_summary"]  # non-empty string
    assert fake_job.title in match["ai_summary"]
    # the AI summary is stored alongside, never blended into, the mechanical reasons
    assert match["ai_summary"] not in match["reasons"]

    # and it is actually in the database, not just the response shape
    jobs = client.get("/jobs?min_score=0", headers=headers).json()
    assert jobs[0]["ai_summary"] == match["ai_summary"]


def test_generation_outage_leaves_reasons_intact(
    client, auth_headers, set_default_preferences, mock_agent_pipeline, monkeypatch, fake_job
):
    """A generation failure must degrade gracefully: run still succeeds, ai_summary
    stays null, and the deterministic reasons are completely unaffected — the same
    resilience guarantee the embedding step already has."""
    from app.agent.generation import GenerationUnavailable

    headers, _ = auth_headers
    set_default_preferences(headers)
    mock_agent_pipeline([fake_job])

    def _boom(post, preferences):
        raise GenerationUnavailable("no key configured")

    monkeypatch.setattr("app.agent.runner.generate_match_explanation", _boom)

    run = client.post("/runs", headers=headers).json()
    detail = client.get(f"/runs/{run['id']}", headers=headers).json()

    assert detail["status"] == "success"  # a generation outage must not fail the run
    match = detail["matches"][0]
    assert match["ai_summary"] is None
    assert match["final_score"] == 91  # scoring is untouched
    assert any("required skill" in reason for reason in match["reasons"])


def test_generation_capped_to_top_n_by_score(
    client, auth_headers, set_default_preferences, mock_agent_pipeline, monkeypatch
):
    """With more matched jobs than GENERATION_MAX_PER_RUN, only the top N by final
    score get a summary; the rest are still scored and the run still succeeds."""
    from app.agent.types import JobPost
    from app.core.config import settings

    monkeypatch.setattr(settings, "generation_max_per_run", 2)

    headers, _ = auth_headers
    set_default_preferences(headers)

    jobs = [
        JobPost(  # final 91
            title="Junior Python Developer", company="Acme", location="Remote",
            description="python sql fastapi backend", apply_url="https://example.com/j/high", source="ex",
        ),
        JobPost(  # final 79
            title="Python Developer", company="Beta", location="Remote",
            description="python backend", apply_url="https://example.com/j/mid", source="ex",
        ),
        JobPost(  # final 67
            title="Junior Python Engineer", company="Gamma", location="Onsite New York",
            description="python role", apply_url="https://example.com/j/low", source="ex",
        ),
    ]
    mock_agent_pipeline(jobs)

    run = client.post("/runs", headers=headers).json()
    detail = client.get(f"/runs/{run['id']}", headers=headers).json()

    assert detail["status"] == "success"
    assert detail["matched_count"] == 3

    summaries = {m["job"]["title"]: m["ai_summary"] for m in detail["matches"]}
    assert summaries["Junior Python Developer"]  # top score -> summarized
    assert summaries["Python Developer"]  # second -> summarized
    assert summaries["Junior Python Engineer"] is None  # beyond the cap -> no summary


def test_run_not_visible_to_other_users(client, make_user, set_default_preferences, mock_agent_pipeline, fake_job):
    owner, _ = make_user(email="owner@example.com")
    intruder, _ = make_user(email="intruder@example.com")
    owner_headers = {"Authorization": f"Bearer {create_access_token(owner.id)}"}
    intruder_headers = {"Authorization": f"Bearer {create_access_token(intruder.id)}"}

    set_default_preferences(owner_headers)
    mock_agent_pipeline([fake_job])
    run = client.post("/runs", headers=owner_headers).json()

    response = client.get(f"/runs/{run['id']}", headers=intruder_headers)
    assert response.status_code == 404

    intruder_jobs = client.get("/jobs", headers=intruder_headers).json()
    assert intruder_jobs == []

    intruder_runs = client.get("/runs", headers=intruder_headers).json()
    assert intruder_runs == []
