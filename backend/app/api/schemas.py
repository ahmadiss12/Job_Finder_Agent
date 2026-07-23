from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    created_at: datetime


class PreferencesBase(BaseModel):
    titles: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    nice_to_have_skills: list[str] = Field(default_factory=list)
    avoid_keywords: list[str] = Field(default_factory=list)
    search_queries: list[str] = Field(default_factory=list)
    seed_urls: list[str] = Field(default_factory=list)
    minimum_score: int = Field(default=50, ge=0, le=100)
    email_to: str | None = None
    email_subject: str = "Top New Job Matches Today"


class PreferencesUpdate(PreferencesBase):
    pass


class PreferencesRead(PreferencesBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    updated_at: datetime


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    company: str
    location: str
    description: str
    salary: str
    requirements: list[str]
    apply_url: str
    source: str


class JobMatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job: JobRead
    keyword_score: int
    semantic_score: float
    final_score: int
    reasons: list[str]
    ai_summary: str | None = None
    first_seen_at: datetime
    last_seen_at: datetime


class SemanticSearchHit(BaseModel):
    job: JobRead
    similarity: float
    final_score: int | None = None


class RunCreate(BaseModel):
    triggered_by: Literal["manual"] = "manual"


class RunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: Literal["running", "success", "failed"]
    triggered_by: Literal["schedule", "manual"]
    scraped_count: int
    new_count: int
    matched_count: int
    error: str | None
    message: str | None = None
    started_at: datetime
    finished_at: datetime | None


class RunDetail(RunRead):
    matches: list[JobMatchRead] = Field(default_factory=list)
