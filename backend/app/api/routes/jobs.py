from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.agent.embeddings import EmbeddingUnavailable, embed_query
from app.api import schemas
from app.api.deps import get_current_user
from app.db.models import Job, JobMatch, User
from app.db.session import get_db

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/search", response_model=list[schemas.SemanticSearchHit])
def semantic_search(
    query: str,
    limit: int = 10,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[schemas.SemanticSearchHit]:
    """RAG-style retrieval: embed the free-text query and rank the whole job catalog
    by vector similarity in Postgres (pgvector), not by keyword overlap."""
    try:
        query_vector = embed_query(query)
    except EmbeddingUnavailable as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Semantic search unavailable: {error}",
        )

    distance = Job.embedding.cosine_distance(query_vector)
    rows = db.execute(
        select(Job, distance.label("distance"), JobMatch.final_score)
        .outerjoin(
            JobMatch,
            (JobMatch.job_id == Job.id) & (JobMatch.user_id == current_user.id),
        )
        .where(Job.embedding.isnot(None))
        .order_by(distance)
        .limit(min(limit, 50))
    ).all()

    return [
        schemas.SemanticSearchHit(
            job=schemas.JobRead.model_validate(job),
            similarity=round(1.0 - dist, 4),
            final_score=final_score,
        )
        for job, dist, final_score in rows
    ]


@router.get("", response_model=list[schemas.JobMatchRead])
def list_jobs(
    q: str | None = None,
    min_score: int = 0,
    location: str | None = None,
    limit: int = 20,
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[schemas.JobMatchRead]:
    query = (
        select(JobMatch, Job)
        .join(Job, Job.id == JobMatch.job_id)
        .where(JobMatch.user_id == current_user.id, JobMatch.final_score >= min_score)
        .order_by(JobMatch.final_score.desc(), JobMatch.last_seen_at.desc())
        .limit(min(limit, 100))
        .offset(offset)
    )

    if q:
        pattern = f"%{q}%"
        query = query.where(
            or_(Job.title.ilike(pattern), Job.company.ilike(pattern), Job.description.ilike(pattern))
        )

    if location:
        query = query.where(Job.location.ilike(f"%{location}%"))

    rows = db.execute(query).all()
    return [
        schemas.JobMatchRead.model_validate({**match.__dict__, "job": job}) for match, job in rows
    ]


@router.get("/{job_id}", response_model=schemas.JobMatchRead)
def job_detail(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.JobMatchRead:
    row = db.execute(
        select(JobMatch, Job)
        .join(Job, Job.id == JobMatch.job_id)
        .where(JobMatch.user_id == current_user.id, Job.id == job_id)
    ).one_or_none()

    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    match, job = row
    return schemas.JobMatchRead.model_validate({**match.__dict__, "job": job})
