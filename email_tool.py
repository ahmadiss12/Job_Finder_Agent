from __future__ import annotations

import os
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path

from models import JobPost


RankedJob = tuple[JobPost, int, list[str]]


@dataclass
class EmailDeliveryResult:
    sent: bool
    preview_path: str
    message: str


def build_email_report(
    ranked_jobs: list[RankedJob],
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
        f"Matching jobs in this report: {len(ranked_jobs)}",
        "",
    ]

    if not ranked_jobs:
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

    for index, (job, score, reasons) in enumerate(ranked_jobs[:max_items], start=1):
        requirements = ", ".join(job.requirements) if job.requirements else "Not listed"
        reason = " ".join(reasons) if reasons else "Matched your preferences."

        lines.extend(
            [
                "",
                f"{index}. {job.title}",
                f"Company: {job.company}",
                f"Score: {score}/100",
                f"Location: {job.location}",
                f"Salary: {job.salary}",
                f"Requirements: {requirements}",
                f"Why: {reason}",
                f"Apply: {job.apply_url}",
                f"Source: {job.source}",
            ]
        )

    if len(ranked_jobs) > max_items:
        lines.extend(["", f"Showing top {max_items} of {len(ranked_jobs)} matching jobs."])

    return "\n".join(lines)


def deliver_email_report(
    report: str,
    subject: str,
    to_address: str,
    preview_path: str = "email_preview.txt",
) -> EmailDeliveryResult:
    save_email_preview(report, preview_path)

    smtp_host = os.getenv("SMTP_HOST", "")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_username = os.getenv("SMTP_USERNAME", "")
    smtp_password = os.getenv("SMTP_PASSWORD", "").replace(" ", "")
    from_address = os.getenv("SMTP_FROM", smtp_username)

    if not to_address or to_address == "your-email@example.com":
        return EmailDeliveryResult(
            sent=False,
            preview_path=preview_path,
            message="Email preview saved. Set email_to in preferences.json to send real email.",
        )

    if not smtp_host or not smtp_username or not smtp_password or not from_address:
        return EmailDeliveryResult(
            sent=False,
            preview_path=preview_path,
            message="Email preview saved. SMTP environment variables are not configured yet.",
        )

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = from_address
    message["To"] = to_address
    message.set_content(report)

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as server:
            server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        return EmailDeliveryResult(
            sent=False,
            preview_path=preview_path,
            message=f"Email preview saved, but sending failed: {error}",
        )

    return EmailDeliveryResult(
        sent=True,
        preview_path=preview_path,
        message=f"Email sent to {to_address}.",
    )


def save_email_preview(report: str, preview_path: str) -> None:
    Path(preview_path).write_text(report, encoding="utf-8")
