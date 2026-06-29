from __future__ import annotations

import json
import re
from html import unescape
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from models import JobPost


class TextOnlyParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.text_parts: list[str] = []

    def handle_data(self, data: str) -> None:
        cleaned_data = data.strip()

        if cleaned_data:
            self.text_parts.append(cleaned_data)


class JobPageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.page_title = ""
        self.meta_title = ""
        self.meta_description = ""
        self.visible_text_parts: list[str] = []
        self.json_ld_blocks: list[str] = []
        self.next_data = ""
        self._is_reading_title = False
        self._is_reading_json_ld = False
        self._is_reading_next_data = False
        self._json_ld_parts: list[str] = []
        self._next_data_parts: list[str] = []
        self._ignored_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_by_name = {name.lower(): value or "" for name, value in attrs}

        if tag in {"style", "noscript", "svg"}:
            self._ignored_depth += 1
            return

        if tag == "title":
            self._is_reading_title = True
            return

        if tag == "meta":
            self._read_meta_tag(attrs_by_name)
            return

        if tag == "script":
            script_id = attrs_by_name.get("id", "")
            script_type = attrs_by_name.get("type", "").lower()

            if script_id == "__NEXT_DATA__":
                self._is_reading_next_data = True
                self._next_data_parts = []
            elif "application/ld+json" in script_type:
                self._is_reading_json_ld = True
                self._json_ld_parts = []
            else:
                self._ignored_depth += 1

    def handle_data(self, data: str) -> None:
        cleaned_data = data.strip()

        if not cleaned_data:
            return

        if self._is_reading_title:
            self.page_title = join_clean_text([self.page_title, cleaned_data])
            return

        if self._is_reading_json_ld:
            self._json_ld_parts.append(data)
            return

        if self._is_reading_next_data:
            self._next_data_parts.append(data)
            return

        if self._ignored_depth == 0:
            self.visible_text_parts.append(cleaned_data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"style", "noscript", "svg"} and self._ignored_depth:
            self._ignored_depth -= 1
            return

        if tag == "title":
            self._is_reading_title = False
            return

        if tag == "script":
            if self._is_reading_json_ld:
                self._is_reading_json_ld = False
                json_ld_text = "".join(self._json_ld_parts).strip()

                if json_ld_text:
                    self.json_ld_blocks.append(json_ld_text)
            elif self._is_reading_next_data:
                self._is_reading_next_data = False
                self.next_data = "".join(self._next_data_parts).strip()
            elif self._ignored_depth:
                self._ignored_depth -= 1

    def _read_meta_tag(self, attrs_by_name: dict[str, str]) -> None:
        meta_name = attrs_by_name.get("name", "").lower()
        meta_property = attrs_by_name.get("property", "").lower()
        content = attrs_by_name.get("content", "").strip()

        if not content:
            return

        if meta_property == "og:title" and not self.meta_title:
            self.meta_title = content

        if meta_name == "description" and not self.meta_description:
            self.meta_description = content

        if meta_property == "og:description" and not self.meta_description:
            self.meta_description = content


def scrape_jobs_from_page(
    url: str,
    fallback_title: str = "",
    fallback_description: str = "",
    timeout_seconds: int = 15,
) -> list[JobPost]:
    html = fetch_html(url, timeout_seconds=timeout_seconds)

    greenhouse_job = extract_greenhouse_job_from_remix(html, url)

    if greenhouse_job:
        return [greenhouse_job]

    parser = JobPageParser()
    parser.feed(html)

    next_data_jobs = extract_jobs_from_next_data(parser.next_data, url)

    if next_data_jobs:
        return next_data_jobs

    json_ld_job = extract_job_from_json_ld(parser.json_ld_blocks, url)

    if json_ld_job:
        return [json_ld_job]

    page_title = first_non_empty(parser.meta_title, parser.page_title, fallback_title, "Unknown job")
    company_title = first_non_empty(parser.page_title, parser.meta_title, fallback_title)
    visible_text = join_clean_text(parser.visible_text_parts)
    description = first_non_empty(parser.meta_description, fallback_description, visible_text[:1500])
    location = infer_location(visible_text)
    company = infer_company(company_title, url)

    return [
        JobPost(
            title=clean_title(page_title),
            company=company,
            location=location,
            description=clean_text(description),
            apply_url=url,
            source=urlparse(url).netloc,
            requirements=extract_requirements_from_text(visible_text),
        )
    ]


def scrape_job_page(
    url: str,
    fallback_title: str = "",
    fallback_description: str = "",
    timeout_seconds: int = 15,
) -> JobPost:
    jobs = scrape_jobs_from_page(
        url=url,
        fallback_title=fallback_title,
        fallback_description=fallback_description,
        timeout_seconds=timeout_seconds,
    )

    if not jobs:
        raise RuntimeError("No jobs found on page.")

    return jobs[0]


def fetch_html(url: str, timeout_seconds: int) -> str:
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 JobFinderAgent/0.1",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )

    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            content_type = response.headers.get("Content-Type", "")
            charset = response.headers.get_content_charset() or "utf-8"

            if "text/html" not in content_type and "application/xhtml" not in content_type:
                raise RuntimeError(f"Page is not HTML: {content_type}")

            return response.read().decode(charset, errors="replace")
    except HTTPError as error:
        raise RuntimeError(f"HTTP {error.code}") from error
    except URLError as error:
        raise RuntimeError(str(error.reason)) from error
    except TimeoutError as error:
        raise RuntimeError("request timed out") from error


def extract_greenhouse_job_from_remix(html: str, url: str) -> JobPost | None:
    match = re.search(r"<script>window\.__remixContext = (.*?)</script>", html, re.S)

    if not match:
        return None

    try:
        data = json.loads(match.group(1).strip().rstrip(";"))
    except json.JSONDecodeError:
        return None

    loader_data = find_key(data, "loaderData")

    if not isinstance(loader_data, dict):
        return None

    job_post = find_key(loader_data, "jobPost")

    if not isinstance(job_post, dict):
        return None

    title = clean_text(str(job_post.get("title", "")))
    company = clean_text(str(job_post.get("company_name", "")))
    content = clean_html_text(str(job_post.get("content", "")))
    location = format_greenhouse_location(
        title=title,
        location=clean_text(str(job_post.get("job_post_location", ""))),
    )
    apply_url = first_non_empty(str(job_post.get("public_url", "")), url)

    if not title or not company:
        return None

    return JobPost(
        title=title,
        company=company,
        location=location,
        description=content[:1500],
        apply_url=apply_url,
        source=urlparse(url).netloc,
        salary=extract_greenhouse_salary(job_post),
        requirements=extract_requirements_from_text(content),
    )


def format_greenhouse_location(title: str, location: str) -> str:
    if "remote" in title.lower() and location:
        return f"Remote, {location}"

    if "remote" in title.lower():
        return "Remote"

    return location or "Unknown location"


def extract_greenhouse_salary(job_post: dict[str, object]) -> str:
    pay_ranges = job_post.get("pay_ranges", [])

    if not isinstance(pay_ranges, list) or not pay_ranges:
        return "Not listed"

    first_range = pay_ranges[0]

    if not isinstance(first_range, dict):
        return "Not listed"

    minimum = clean_text(str(first_range.get("min_value", "")))
    maximum = clean_text(str(first_range.get("max_value", "")))
    currency = clean_text(str(first_range.get("currency", "")))
    unit = clean_text(str(first_range.get("unit", ""))).lower()

    if minimum and maximum:
        salary = f"{currency} {minimum}-{maximum}".strip()
    else:
        salary = f"{currency} {minimum or maximum}".strip()

    return f"{salary} {unit}".strip() or "Not listed"


def extract_job_from_json_ld(json_ld_blocks: list[str], url: str) -> JobPost | None:
    for block in json_ld_blocks:
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue

        job_data = find_job_posting(data)

        if not job_data:
            continue

        title = clean_text(str(job_data.get("title", ""))) or "Unknown job"
        company = extract_company(job_data) or infer_company(title, url)
        location = extract_location(job_data) or "Unknown location"
        description = clean_html_text(str(job_data.get("description", "")))
        apply_url = first_non_empty(str(job_data.get("url", "")), url)

        return JobPost(
            title=title,
            company=company,
            location=location,
            description=description,
            apply_url=apply_url,
            source=urlparse(url).netloc,
            salary=extract_salary(job_data),
            requirements=extract_requirements_from_text(description),
        )

    return None


def extract_jobs_from_next_data(next_data: str, page_url: str) -> list[JobPost]:
    if not next_data:
        return []

    try:
        data = json.loads(next_data)
    except json.JSONDecodeError:
        return []

    openings = find_key(data, "initialJobOpenings")

    if not isinstance(openings, list):
        return []

    jobs = []

    for opening in openings:
        if not isinstance(opening, dict):
            continue

        job = job_post_from_opening(opening, page_url)

        if job:
            jobs.append(job)

    return jobs


def find_key(data: object, target_key: str) -> object | None:
    if isinstance(data, dict):
        if target_key in data:
            return data[target_key]

        for value in data.values():
            found_value = find_key(value, target_key)

            if found_value is not None:
                return found_value

    if isinstance(data, list):
        for item in data:
            found_value = find_key(item, target_key)

            if found_value is not None:
                return found_value

    return None


def job_post_from_opening(opening: dict[str, object], page_url: str) -> JobPost | None:
    title = clean_text(str(opening.get("roleTitle", "")))
    apply_url = clean_text(str(opening.get("url", "")))

    if not title or not apply_url:
        return None

    company_data = opening.get("company", {})
    company = "Unknown company"

    if isinstance(company_data, dict):
        company = clean_text(str(company_data.get("name", ""))) or company

    description = first_non_empty(
        str(opening.get("twoLineJobDescriptionSummary", "")),
        str(opening.get("jobDescriptionSummary", "")),
        localized_field(opening, "roleDescription"),
    )

    if opening.get("isJunior"):
        description = f"Junior level. {description}"

    return JobPost(
        title=title,
        company=company,
        location=format_opening_location(opening),
        description=description,
        apply_url=apply_url,
        source=f"{urlparse(page_url).netloc} listing",
        salary=extract_opening_salary(opening),
        requirements=extract_opening_requirements(opening),
    )


def format_opening_location(opening: dict[str, object]) -> str:
    location = clean_text(str(opening.get("location", "")))
    location_type = clean_text(str(opening.get("locationType", ""))).lower()

    if location_type == "remote" and location:
        return f"Remote, {location}"

    if location_type == "remote":
        return "Remote"

    return location or "Unknown location"


def extract_opening_salary(opening: dict[str, object]) -> str:
    salary_range = opening.get("salaryRange")

    if isinstance(salary_range, dict):
        human_salary = clean_text(str(salary_range.get("salaryHumanReadableText", "")))

        if human_salary:
            return human_salary

    return "Not listed"


def extract_opening_requirements(opening: dict[str, object]) -> list[str]:
    tech_stack = opening.get("techStack", [])

    if isinstance(tech_stack, list):
        requirements = [clean_text(str(item)) for item in tech_stack if clean_text(str(item))]

        if requirements:
            return requirements

    requirements_text = localized_field(opening, "roleRequirements")
    return extract_requirements_from_text(requirements_text)


def localized_field(data: dict[str, object], base_name: str) -> str:
    for key, value in data.items():
        if key.startswith(base_name) and value:
            return clean_html_text(str(value))

    return ""


def find_job_posting(data: object) -> dict[str, object] | None:
    if isinstance(data, list):
        for item in data:
            job_posting = find_job_posting(item)

            if job_posting:
                return job_posting

    if isinstance(data, dict):
        item_type = data.get("@type", "")

        if isinstance(item_type, list):
            has_job_type = any(str(value).lower() == "jobposting" for value in item_type)
        else:
            has_job_type = str(item_type).lower() == "jobposting"

        if has_job_type:
            return data

        graph = data.get("@graph")

        if graph:
            return find_job_posting(graph)

    return None


def extract_company(job_data: dict[str, object]) -> str:
    organization = job_data.get("hiringOrganization", {})

    if isinstance(organization, dict):
        return clean_text(str(organization.get("name", "")))

    return ""


def extract_location(job_data: dict[str, object]) -> str:
    job_location_type = clean_text(str(job_data.get("jobLocationType", "")))

    if job_location_type.upper() == "TELECOMMUTE":
        return "Remote"

    applicant_location = job_data.get("applicantLocationRequirements", {})

    if isinstance(applicant_location, dict):
        name = clean_text(str(applicant_location.get("name", "")))

        if name:
            return name

    job_location = job_data.get("jobLocation", {})

    if isinstance(job_location, list):
        locations = [extract_place_location(location) for location in job_location]
        return ", ".join(location for location in locations if location)

    if isinstance(job_location, dict):
        return extract_place_location(job_location)

    return ""


def extract_salary(job_data: dict[str, object]) -> str:
    base_salary = job_data.get("baseSalary", {})

    if not isinstance(base_salary, dict):
        return "Not listed"

    currency = clean_text(str(base_salary.get("currency", "")))
    value = base_salary.get("value", {})

    if isinstance(value, dict):
        minimum = clean_text(str(value.get("minValue", "")))
        maximum = clean_text(str(value.get("maxValue", "")))
        unit = clean_text(str(value.get("unitText", ""))).lower()

        if minimum and maximum:
            salary = f"{currency} {minimum}-{maximum}".strip()
        else:
            salary = f"{currency} {minimum or maximum}".strip()

        return f"{salary} {unit}".strip()

    return "Not listed"


def extract_place_location(location_data: dict[str, object]) -> str:
    address = location_data.get("address", {})

    if isinstance(address, dict):
        parts = [
            clean_text(str(address.get("addressLocality", ""))),
            clean_text(str(address.get("addressRegion", ""))),
            clean_text(str(address.get("addressCountry", ""))),
        ]
        return ", ".join(part for part in parts if part)

    return clean_text(str(location_data.get("name", "")))


def infer_location(text: str) -> str:
    lowered_text = text.lower()

    if "remote" in lowered_text:
        return "Remote"

    location_keywords = [
        "United States",
        "USA",
        "US",
        "Canada",
        "Europe",
        "Lebanon",
        "Beirut",
    ]

    for location in location_keywords:
        if location.lower() in lowered_text:
            return location

    return "Unknown location"


def infer_company(title: str, url: str) -> str:
    title_parts = re.split(r"\s[-|]\s|\sat\s", title, maxsplit=1, flags=re.IGNORECASE)

    if len(title_parts) > 1:
        return clean_text(title_parts[-1])

    domain = urlparse(url).netloc.replace("www.", "")
    return domain.split(".")[0].title() if domain else "Unknown company"


def clean_title(title: str) -> str:
    title = clean_text(title)
    title = re.sub(r"^Job Application for\s+", "", title, flags=re.IGNORECASE)
    title = re.split(r"\sat\s", title, maxsplit=1, flags=re.IGNORECASE)[0]
    return re.split(r"\s[-|]\s", title, maxsplit=1)[0] or title


def clean_html_text(html_text: str) -> str:
    parser = TextOnlyParser()
    parser.feed(html_text)
    return clean_text(" ".join(parser.text_parts) or html_text)


def extract_requirements_from_text(text: str) -> list[str]:
    common_skills = [
        "Python",
        "SQL",
        "API",
        "FastAPI",
        "JavaScript",
        "TypeScript",
        "Node.js",
        "AWS",
        "Azure",
        "Google Cloud Platform",
        "LLM",
        "RAG",
        "Automation",
        "Machine Learning",
    ]
    lowered_text = text.lower()
    return [skill for skill in common_skills if skill.lower() in lowered_text]


def clean_text(text: str) -> str:
    text = unescape(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def join_clean_text(parts: list[str]) -> str:
    return clean_text(" ".join(part for part in parts if part))


def first_non_empty(*values: str) -> str:
    for value in values:
        cleaned_value = clean_text(value)

        if cleaned_value:
            return cleaned_value

    return ""
