from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class JobPreferences:
    titles: list[str]
    locations: list[str]
    required_skills: list[str]
    nice_to_have_skills: list[str]
    avoid_keywords: list[str]
    search_queries: list[str]
    seed_urls: list[str]
    minimum_score: int
    email_to: str = ""
    email_subject: str = "Top New Job Matches Today"
    email_preview_path: str = "email_preview.txt"


@dataclass
class JobPost:
    title: str
    company: str
    location: str
    description: str
    apply_url: str
    source: str
    salary: str = "Not listed"
    requirements: list[str] = field(default_factory=list)

    @property
    def searchable_text(self) -> str:
        requirements_text = " ".join(self.requirements)
        return f"{self.title} {self.company} {self.location} {self.description} {self.salary} {requirements_text}".lower()
