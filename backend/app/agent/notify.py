from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings
from app.db.models import Job, JobMatch

logger = logging.getLogger(__name__)


def build_email_report(
    matches: list[tuple[JobMatch, Job]],
    scraped_count: int,
    new_count: int,
    max_items: int = 10,
) -> str:
    lines = [
        "Job Finder Agent Report",
        "=" * 40,
        "",
        f"Scraped jobs: {scraped_count}",
        f"New jobs: {new_count}",
        f"Matching jobs in this report: {len(matches)}",
        "",
    ]

    if not matches:
        lines.extend(
            [
                "No new jobs matched your preferences in this run.",
                "",
                "The agent still updated its memory so it can detect new jobs later.",
            ]
        )
        return "\n".join(lines)

    lines.append("Top Matches")
    lines.append("-" * 40)

    for index, (match, job) in enumerate(matches[:max_items], start=1):
        requirements = ", ".join(job.requirements) if job.requirements else "Not listed"
        reason = " ".join(match.reasons) if match.reasons else "Matched your preferences."

        lines.extend(
            [
                "",
                f"{index}. {job.title}",
                f"Company: {job.company}",
                f"Score: {match.final_score}/100",
                f"Location: {job.location}",
                f"Salary: {job.salary}",
                f"Requirements: {requirements}",
                f"Why: {reason}",
                f"Apply: {job.apply_url}",
                f"Source: {job.source}",
            ]
        )

    if len(matches) > max_items:
        lines.extend(["", f"Showing top {max_items} of {len(matches)} matching jobs."])

    return "\n".join(lines)


def send_email_report(report: str, subject: str, to_address: str) -> bool:
    smtp_password = settings.smtp_password.replace(" ", "")
    from_address = settings.smtp_from or settings.smtp_username

    if not to_address:
        return False

    if not settings.smtp_host or not settings.smtp_username or not smtp_password or not from_address:
        logger.info("SMTP not configured; skipping email to %s", to_address)
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = from_address
    message["To"] = to_address
    message.set_content(report)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
            server.starttls()
            server.login(settings.smtp_username, smtp_password)
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        logger.warning("Email sending failed: %s", error)
        return False

    return True
