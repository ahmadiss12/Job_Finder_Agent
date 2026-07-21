from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.runner import execute_run
from app.api import schemas
from app.api.deps import get_current_user
from app.db.models import Job, JobMatch, Run, User
from app.db.session import get_db

router = APIRouter(prefix="/runs", tags=["runs"])


@router.post("", response_model=schemas.RunRead, status_code=status.HTTP_202_ACCEPTED)
def trigger_run(
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Run:
    already_running = db.execute(
        select(Run).where(Run.user_id == current_user.id, Run.status == "running")
    ).scalar_one_or_none()

    if already_running is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A run is already in progress.",
        )

    run = Run(user_id=current_user.id, status="running", triggered_by="manual")
    db.add(run)
    db.commit()
    db.refresh(run)

    background_tasks.add_task(execute_run, run.id)
    return run


@router.get("", response_model=list[schemas.RunRead])
def list_runs(
    limit: int = 20,
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Run]:
    return list(
        db.execute(
            select(Run)
            .where(Run.user_id == current_user.id)
            .order_by(Run.started_at.desc())
            .limit(min(limit, 100))
            .offset(offset)
        ).scalars()
    )


def _get_own_run(run_id: uuid.UUID, current_user: User, db: Session) -> Run:
    run = db.get(Run, run_id)

    if run is None or run.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")

    return run


@router.get("/{run_id}", response_model=schemas.RunDetail)
def run_detail(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.RunDetail:
    run = _get_own_run(run_id, current_user, db)

    rows = db.execute(
        select(JobMatch, Job)
        .join(Job, Job.id == JobMatch.job_id)
        .where(JobMatch.run_id == run.id, JobMatch.final_score > 0)
        .order_by(JobMatch.final_score.desc())
        .limit(50)
    ).all()

    detail = schemas.RunDetail.model_validate(run)
    detail.matches = [
        schemas.JobMatchRead.model_validate({**match.__dict__, "job": job}) for match, job in rows
    ]
    return detail


@router.get("/{run_id}/status", response_model=schemas.RunRead)
def run_status(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Run:
    return _get_own_run(run_id, current_user, db)
