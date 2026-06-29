from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from models import JobPost


JobMemory = dict[str, dict[str, object]]


def load_job_memory(file_path: str = "jobs_memory.json") -> JobMemory:
    path = Path(file_path)

    if not path.exists():
        return {}

    try:
        raw_memory = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Memory file is not valid JSON: {file_path}") from error

    if not isinstance(raw_memory, dict):
        raise RuntimeError(f"Memory file should contain a JSON object: {file_path}")

    return raw_memory


def find_new_jobs(jobs: list[JobPost], memory: JobMemory) -> list[JobPost]:
    return [job for job in jobs if build_job_key(job) not in memory]


def update_job_memory(
    jobs: list[JobPost],
    memory: JobMemory,
    file_path: str = "jobs_memory.json",
) -> JobMemory:
    updated_memory = dict(memory)
    current_time = datetime.now(timezone.utc).isoformat()

    for job in jobs:
        job_key = build_job_key(job)
        existing_record = updated_memory.get(job_key, {})
        job_record = asdict(job)

        job_record["job_key"] = job_key
        job_record["first_seen_at"] = existing_record.get("first_seen_at", current_time)
        job_record["last_seen_at"] = current_time

        updated_memory[job_key] = job_record

    Path(file_path).write_text(
        json.dumps(updated_memory, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return updated_memory


def build_job_key(job: JobPost) -> str:
    identity = job.apply_url.strip().lower().rstrip("/")

    if not identity:
        identity = f"{job.company}|{job.title}|{job.location}".lower()

    return hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
