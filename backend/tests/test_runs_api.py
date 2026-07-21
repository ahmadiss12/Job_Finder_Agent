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
