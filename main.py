from __future__ import annotations

import json
from pathlib import Path

from email_tool import build_email_report, deliver_email_report
from models import JobPost, JobPreferences
from scraper_tool import scrape_jobs_from_page
from search_tool import SearchResult, search_web
from storage_tool import find_new_jobs, load_job_memory, update_job_memory


def load_preferences(file_path: str = "preferences.json") -> JobPreferences:
    raw_preferences = json.loads(Path(file_path).read_text(encoding="utf-8"))
    return JobPreferences(**raw_preferences)


def contains_any(text: str, keywords: list[str]) -> bool:
    return any(keyword.lower() in text for keyword in keywords)


def count_matches(text: str, keywords: list[str]) -> int:
    return sum(1 for keyword in keywords if keyword.lower() in text)


def title_matches(job_title: str, target_titles: list[str]) -> bool:
    job_words = set(relevant_words(job_title))

    for target_title in target_titles:
        target_words = relevant_words(target_title)
        matching_words = [word for word in target_words if word in job_words]

        if len(matching_words) >= 2:
            return True

    return False


def relevant_words(text: str) -> list[str]:
    words = []

    for word in text.lower().replace("-", " ").replace("/", " ").split():
        cleaned_word = "".join(character for character in word if character.isalnum())

        if len(cleaned_word) >= 2:
            words.append(cleaned_word)

    return words


def score_job(job: JobPost, preferences: JobPreferences) -> tuple[int, list[str]]:
    score = 0
    reasons: list[str] = []
    text = job.searchable_text

    if contains_any(text, preferences.avoid_keywords):
        return 0, ["Rejected because it contains an avoid keyword."]

    if title_matches(job.title, preferences.titles):
        score += 30
        reasons.append("The job title is close to your target roles.")

    if contains_any(job.location.lower(), [location.lower() for location in preferences.locations]):
        score += 20
        reasons.append("The location matches your preference.")

    required_skill_matches = count_matches(text, preferences.required_skills)
    if required_skill_matches:
        points = required_skill_matches * 15
        score += points
        reasons.append(f"It matches {required_skill_matches} required skill(s).")

    nice_skill_matches = count_matches(text, preferences.nice_to_have_skills)
    if nice_skill_matches:
        points = nice_skill_matches * 5
        score += points
        reasons.append(f"It matches {nice_skill_matches} nice-to-have skill(s).")

    return min(score, 100), reasons


def get_sample_jobs() -> list[JobPost]:
    return [
        JobPost(
            title="Junior Python Developer",
            company="BrightApps",
            location="Remote",
            description="Build Python APIs, work with SQL databases, and automate internal workflows.",
            apply_url="https://example.com/jobs/junior-python-developer",
            source="sample",
            salary="$60k-$80k",
            requirements=["Python", "SQL", "APIs"],
        ),
        JobPost(
            title="Senior Backend Engineer",
            company="ScaleForge",
            location="United States",
            description="Lead backend projects using Python, FastAPI, and cloud infrastructure.",
            apply_url="https://example.com/jobs/senior-backend-engineer",
            source="sample",
            salary="Not listed",
            requirements=["Python", "FastAPI"],
        ),
        JobPost(
            title="Junior AI Engineer",
            company="DataNest",
            location="Remote",
            description="Create LLM tools, build automation scripts, and connect AI features to APIs.",
            apply_url="https://example.com/jobs/junior-ai-engineer",
            source="sample",
            salary="Not listed",
            requirements=["LLM", "Automation", "APIs"],
        ),
    ]


def rank_jobs(jobs: list[JobPost], preferences: JobPreferences) -> list[tuple[JobPost, int, list[str]]]:
    ranked_jobs = []

    for job in jobs:
        score, reasons = score_job(job, preferences)
        if score >= preferences.minimum_score:
            ranked_jobs.append((job, score, reasons))

    return sorted(ranked_jobs, key=lambda item: item[1], reverse=True)


def search_for_job_links(preferences: JobPreferences, results_per_query: int = 3) -> list[SearchResult]:
    search_results: list[SearchResult] = []
    seen_urls: set[str] = set()

    for query in preferences.search_queries:
        print(f"Searching: {query}")

        try:
            results = search_web(query, max_results=results_per_query)
        except RuntimeError as error:
            print(f"   Search skipped: {error}")
            continue

        for result in results:
            if result.url in seen_urls:
                continue

            seen_urls.add(result.url)
            search_results.append(result)

    return search_results


def seed_results_from_preferences(preferences: JobPreferences) -> list[SearchResult]:
    seed_results = []

    for url in preferences.seed_urls:
        seed_results.append(
            SearchResult(
                title="Seed job page from preferences",
                url=url,
                snippet="Used when live search does not return links.",
            )
        )

    return seed_results


def scrape_jobs_from_results(search_results: list[SearchResult], max_pages: int = 5) -> list[JobPost]:
    scraped_jobs: list[JobPost] = []

    for result in search_results[:max_pages]:
        print(f"Scraping: {result.url}")

        try:
            jobs = scrape_jobs_from_page(
                result.url,
                fallback_title=result.title,
                fallback_description=result.snippet,
            )
        except RuntimeError as error:
            print(f"   Skipped: {error}")
            continue

        scraped_jobs.extend(jobs)

    return scraped_jobs


def print_search_results(search_results: list[SearchResult]) -> None:
    print("Collected job links")
    print("=" * 40)

    if not search_results:
        print("No search results found.")
        return

    for index, result in enumerate(search_results, start=1):
        print(f"{index}. {result.title}")
        print(f"   URL: {result.url}")

        if result.snippet:
            print(f"   Snippet: {result.snippet}")

        print()


def print_ranked_jobs(
    ranked_jobs: list[tuple[JobPost, int, list[str]]],
    heading: str,
    max_items: int = 10,
) -> None:
    print(heading)
    print("=" * 40)

    if not ranked_jobs:
        print("No jobs matched your preferences yet.")
        return

    shown_jobs = ranked_jobs[:max_items]

    for index, (job, score, reasons) in enumerate(shown_jobs, start=1):
        print(f"{index}.")
        print(json.dumps(job_to_report_item(job, score, reasons), indent=2))
        print()

    if len(ranked_jobs) > max_items:
        print(f"Showing top {max_items} of {len(ranked_jobs)} matching jobs.")


def job_to_report_item(job: JobPost, score: int, reasons: list[str]) -> dict[str, object]:
    return {
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "salary": job.salary,
        "description": job.description,
        "requirements": job.requirements,
        "apply_url": job.apply_url,
        "source": job.source,
        "match_score": score,
        "reason": " ".join(reasons),
    }


def main() -> None:
    preferences = load_preferences()

    search_results = search_for_job_links(preferences)

    if not search_results:
        print("Live search did not return links, so we will use seed URLs from preferences.")
        search_results = seed_results_from_preferences(preferences)

    print()
    print_search_results(search_results)

    print()
    jobs = scrape_jobs_from_results(search_results)

    heading = "Top scraped job matches"

    if not jobs:
        print("No real pages could be scraped, so we will use sample jobs for now.")
        jobs = get_sample_jobs()
        heading = "Top sample job matches"

    memory = load_job_memory()
    new_jobs = find_new_jobs(jobs, memory)

    print(f"Memory: {len(memory)} remembered job(s).")
    print(f"Scraped: {len(jobs)} job(s).")
    print(f"New: {len(new_jobs)} job(s).")

    if new_jobs:
        jobs_to_rank = new_jobs
        heading = heading.replace("Top", "Top new", 1)
    else:
        jobs_to_rank = []
        heading = "Top new job matches"

    ranked_jobs = rank_jobs(jobs_to_rank, preferences)

    print()
    print_ranked_jobs(ranked_jobs, heading)

    report = build_email_report(
        ranked_jobs=ranked_jobs,
        scraped_count=len(jobs),
        new_count=len(new_jobs),
    )
    email_result = deliver_email_report(
        report=report,
        subject=preferences.email_subject,
        to_address=preferences.email_to,
        preview_path=preferences.email_preview_path,
    )

    print()
    print(email_result.message)
    print(f"Preview file: {email_result.preview_path}")

    update_job_memory(jobs, memory)
    print("Memory updated.")


if __name__ == "__main__":
    main()
