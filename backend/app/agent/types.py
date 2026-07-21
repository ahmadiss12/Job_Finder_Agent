from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str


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
        return (
            f"{self.title} {self.company} {self.location} "
            f"{self.description} {self.salary} {requirements_text}"
        ).lower()
