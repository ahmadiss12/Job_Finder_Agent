from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select

from app.agent.runner import execute_run
from app.core.config import settings
from app.db.models import Run, User
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)


def run_for_all_users() -> None:
    """Daily job: trigger a run for every user that doesn't already have one in flight.
    Replaces the Windows Task Scheduler + run_agent.bat setup from the CLI version."""
    db = SessionLocal()
    try:
        users = db.execute(select(User)).scalars().all()

        for user in users:
            in_flight = db.execute(
                select(Run).where(Run.user_id == user.id, Run.status == "running")
            ).scalar_one_or_none()

            if in_flight is not None:
                logger.info("Skipping scheduled run for %s: one already running", user.email)
                continue

            run = Run(user_id=user.id, status="running", triggered_by="schedule")
            db.add(run)
            db.commit()
            db.refresh(run)
            execute_run(run.id)
    finally:
        db.close()


def start_scheduler() -> BackgroundScheduler | None:
    if not settings.schedule_enabled:
        return None

    scheduler = BackgroundScheduler()
    scheduler.add_job(
        run_for_all_users,
        CronTrigger(hour=settings.schedule_hour, minute=0),
        id="daily-job-search",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Scheduler started: daily run at %02d:00", settings.schedule_hour)
    return scheduler
