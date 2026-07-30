from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/job_finder"

    gemini_api_key: str = ""
    embedding_dimensions: int = 768

    # Generation (Phase 8) — the RAG "G". A one-sentence match explanation per job.
    generation_model: str = "gemini-2.5-flash"
    # Hard cap on generation calls per run, regardless of how many jobs clear the
    # user's minimum score — a fixed worst-case spend ceiling, not a hope.
    generation_max_per_run: int = 10
    generation_max_output_tokens: int = 200

    jwt_secret: str = "change-me"
    jwt_expire_minutes: int = 60 * 24
    cors_origins: str = "http://localhost:3000"
    # Optional regex matched against the request Origin, in addition to the exact
    # cors_origins list — lets ephemeral Vercel preview deployments (whose subdomain
    # changes every push) pass CORS without re-listing each URL. e.g.
    # ^https://job-finder-agent-[a-z0-9-]+\.vercel\.app$
    cors_origin_regex: str = ""

    schedule_enabled: bool = False
    schedule_hour: int = 8

    search_results_per_query: int = 5
    # A ceiling across ALL queries combined, not per query — with N queries this
    # must scale past search_results_per_query * N or later queries barely
    # contribute once earlier ones fill the cap.
    scrape_max_pages: int = 30

    serpapi_api_key: str = ""
    tavily_api_key: str = ""

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""


settings = Settings()
