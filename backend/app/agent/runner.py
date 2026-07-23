from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent import ranking, semantic
from app.agent.embeddings import EmbeddingUnavailable, cosine_similarity, embed_documents, embed_query
from app.agent.generation import GenerationUnavailable, generate_match_explanation
from app.agent.notify import build_email_report, send_email_report
from app.agent.scraper import scrape_jobs_from_page
from app.agent.search import search_web
from app.agent.types import JobPost, SearchResult
from app.core.config import settings
from app.db.models import Job, JobMatch, Preferences, Run
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)


def execute_run(run_id: uuid.UUID) -> None:
    """Entry point for background execution. Owns its session — background tasks
    outlive the request-scoped session the route used."""
    db = SessionLocal()
    try:
        run = db.get(Run, run_id)
        if run is None:
            logger.error("Run %s not found", run_id)
            return

        try:
            _execute(db, run)
            run.status = "success"
        except Exception as error:  # a failed run must land in the DB, not just the log
            logger.exception("Run %s failed", run_id)
            db.rollback()
            run = db.get(Run, run_id)
            run.status = "failed"
            run.error = str(error)[:2000]

        run.finished_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()


def _execute(db: Session, run: Run) -> None:
    preferences = db.execute(
        select(Preferences).where(Preferences.user_id == run.user_id)
    ).scalar_one_or_none()

    if preferences is None:
        raise RuntimeError("No preferences configured for this user yet.")

    search_results = _search_for_links(preferences)
    used_seeds = False

    if not search_results:
        logger.info("Run %s: live search returned nothing, using seed URLs", run.id)
        used_seeds = True
        search_results = [
            SearchResult(title="Seed job page from preferences", url=url, snippet="")
            for url in preferences.seed_urls
        ]

    scraped_jobs = _scrape_results(search_results)
    run.scraped_count = len(scraped_jobs)
    db.commit()

    _store_and_score(db, run, preferences, scraped_jobs)
    run.message = _describe_run(preferences, search_results, used_seeds, run)
    db.commit()

    _notify(db, run, preferences)


def _describe_run(
    preferences: Preferences,
    search_results: list[SearchResult],
    used_seeds: bool,
    run: Run,
) -> str:
    """One plain sentence about what actually happened, so a run that finds
    nothing explains itself in the UI instead of silently showing zeros."""
    if not preferences.search_queries and not preferences.seed_urls:
        return "No search queries or seed URLs are configured — add some in Preferences, then run again."

    if used_seeds and not search_results:
        return "Web search returned no links and no seed URLs are set — try different search queries."

    source = (
        f"seed URLs ({len(search_results)})"
        if used_seeds
        else f"{len(preferences.search_queries)} web search(es) → {len(search_results)} links"
    )

    if run.scraped_count == 0:
        return f"{source}, but no page could be scraped into a job — the sites may be blocking automated access."

    if run.new_count == 0:
        return f"{source}; scraped {run.scraped_count} job(s), all already known from earlier runs."

    return (
        f"{source}; scraped {run.scraped_count} job(s), "
        f"{run.new_count} new, {run.matched_count} above your minimum score."
    )


def _search_for_links(preferences: Preferences) -> list[SearchResult]:
    results: list[SearchResult] = []
    seen_urls: set[str] = set()

    for query in preferences.search_queries:
        logger.info("Searching: %s", query)
        try:
            query_results = search_web(query, max_results=settings.search_results_per_query)
        except RuntimeError as error:
            logger.warning("Search skipped for %r: %s", query, error)
            continue

        for result in query_results:
            if result.url not in seen_urls:
                seen_urls.add(result.url)
                results.append(result)

    return results


def _scrape_results(search_results: list[SearchResult]) -> list[JobPost]:
    scraped: list[JobPost] = []

    for result in search_results[: settings.scrape_max_pages]:
        logger.info("Scraping: %s", result.url)
        try:
            scraped.extend(
                scrape_jobs_from_page(
                    result.url,
                    fallback_title=result.title,
                    fallback_description=result.snippet,
                )
            )
        except RuntimeError as error:
            logger.warning("Scrape skipped for %s: %s", result.url, error)

    return scraped


def _store_and_score(
    db: Session,
    run: Run,
    preferences: Preferences,
    scraped_jobs: list[JobPost],
) -> None:
    """Upsert scraped jobs into the shared catalog, then score the ones this user
    hasn't seen before. Every newly-seen job gets a JobMatch row (that's the per-user
    memory); matched_count only counts those at or above minimum_score."""
    now = datetime.now(timezone.utc)
    seen_keys: set[str] = set()
    pending: list[tuple[JobPost, Job]] = []

    for post in scraped_jobs:
        job_key = ranking.build_job_key(post)
        if job_key in seen_keys:
            continue
        seen_keys.add(job_key)

        job = db.execute(select(Job).where(Job.job_key == job_key)).scalar_one_or_none()

        if job is None:
            job = Job(
                job_key=job_key,
                title=post.title,
                company=post.company,
                location=post.location,
                description=post.description,
                salary=post.salary,
                requirements=post.requirements,
                apply_url=post.apply_url,
                source=post.source,
            )
            db.add(job)
            db.flush()
        else:
            job.last_seen_at = now

        existing_match = db.execute(
            select(JobMatch).where(JobMatch.user_id == run.user_id, JobMatch.job_id == job.id)
        ).scalar_one_or_none()

        if existing_match is not None:
            existing_match.last_seen_at = now
            continue

        pending.append((post, job))

    preference_vector = _embed_pending(pending, preferences)

    new_count = 0
    matched_count = 0
    # (final_score, post, match) for every job at/above the minimum — the candidates
    # for a generated AI summary once the whole batch is scored.
    matched: list[tuple[int, JobPost, JobMatch]] = []

    for post, job in pending:
        keyword_score, reasons, rejected = ranking.score_job(post, preferences)
        semantic_raw = 0.0

        if rejected:
            final_score = 0
        elif preference_vector is not None and job.embedding is not None:
            semantic_raw = cosine_similarity(preference_vector, list(job.embedding))
            relevance = semantic.rescale_cosine(semantic_raw)
            final_score = ranking.blend_scores(keyword_score, relevance)
            reasons.append(f"Semantic similarity to your profile: {semantic_raw:.2f}.")
        else:
            final_score = ranking.blend_scores(keyword_score, None)

        match = JobMatch(
            user_id=run.user_id,
            job_id=job.id,
            run_id=run.id,
            keyword_score=keyword_score,
            semantic_score=round(semantic_raw, 4),
            final_score=final_score,
            reasons=reasons,
        )
        db.add(match)
        new_count += 1

        if final_score >= preferences.minimum_score:
            matched_count += 1
            matched.append((final_score, post, match))

    run.new_count = new_count
    run.matched_count = matched_count

    _generate_summaries(matched, preferences)


def _generate_summaries(
    matched: list[tuple[int, JobPost, "JobMatch"]],
    preferences: Preferences,
) -> None:
    """The RAG generation step (Phase 8). Runs only for jobs that cleared the user's
    minimum score — never every scraped job — and only for the top GENERATION_MAX_PER_RUN
    of those, so spend is bounded no matter how many jobs match. A failure degrades to
    the deterministic template reasons already on the row and never fails the run,
    mirroring the embedding fallback."""
    if not matched:
        return

    top_matches = sorted(matched, key=lambda item: item[0], reverse=True)[
        : settings.generation_max_per_run
    ]

    for _, post, match in top_matches:
        try:
            match.ai_summary = generate_match_explanation(post, preferences)
        except GenerationUnavailable as error:
            # Bounded by the per-run cap above, so even a fully-unavailable model
            # costs at most GENERATION_MAX_PER_RUN cheap failures — no summary, but
            # the run and its deterministic scoring are untouched.
            logger.warning("Generation skipped for %r: %s", post.title, error)


def _embed_pending(
    pending: list[tuple[JobPost, Job]],
    preferences: Preferences,
) -> list[float] | None:
    """Embed the preference profile and any pending jobs the catalog hasn't embedded
    yet. Returns the profile vector, or None when embeddings are unavailable — the
    run then falls back to keyword-only scoring rather than failing."""
    if not pending:
        return None

    try:
        preference_vector = embed_query(semantic.build_preference_profile(preferences))

        missing = [(post, job) for post, job in pending if job.embedding is None]
        if missing:
            vectors = embed_documents([semantic.build_job_document(post) for post, _ in missing])
            for (_, job), vector in zip(missing, vectors):
                job.embedding = vector

        return preference_vector
    except EmbeddingUnavailable as error:
        logger.warning("Embeddings unavailable, keyword-only scoring: %s", error)
        return None


def _notify(db: Session, run: Run, preferences: Preferences) -> None:
    if not preferences.email_to:
        return

    rows = db.execute(
        select(JobMatch, Job)
        .join(Job, Job.id == JobMatch.job_id)
        .where(
            JobMatch.run_id == run.id,
            JobMatch.final_score >= preferences.minimum_score,
        )
        .order_by(JobMatch.final_score.desc())
    ).all()

    matches = [(match, job) for match, job in rows]
    report = build_email_report(
        matches=matches,
        scraped_count=run.scraped_count,
        new_count=run.new_count,
    )

    if send_email_report(report, preferences.email_subject, preferences.email_to):
        logger.info("Run %s: email sent to %s", run.id, preferences.email_to)
