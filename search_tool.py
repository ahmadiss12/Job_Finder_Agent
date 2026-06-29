from __future__ import annotations

import json
import os
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote_plus, unquote, urlparse
from urllib.request import Request, urlopen


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str


def search_web(query: str, max_results: int = 5, timeout_seconds: int = 15) -> list[SearchResult]:
    serpapi_api_key = os.getenv("SERPAPI_API_KEY", "").strip()
    tavily_api_key = os.getenv("TAVILY_API_KEY", "").strip()

    if serpapi_api_key:
        try:
            return search_serpapi(
                query=query,
                api_key=serpapi_api_key,
                max_results=max_results,
                timeout_seconds=timeout_seconds,
            )
        except RuntimeError as error:
            print(f"   SerpAPI search failed, trying Tavily/DuckDuckGo: {error}")

    if tavily_api_key:
        try:
            return search_tavily(
                query=query,
                api_key=tavily_api_key,
                max_results=max_results,
                timeout_seconds=timeout_seconds,
            )
        except RuntimeError as error:
            print(f"   Tavily search failed, trying DuckDuckGo: {error}")

    return search_duckduckgo(
        query=query,
        max_results=max_results,
        timeout_seconds=timeout_seconds,
    )


def search_serpapi(
    query: str,
    api_key: str,
    max_results: int = 5,
    timeout_seconds: int = 15,
) -> list[SearchResult]:
    encoded_query = quote_plus(query)
    encoded_api_key = quote_plus(api_key)
    search_url = (
        "https://serpapi.com/search.json"
        f"?engine=google&q={encoded_query}&api_key={encoded_api_key}&num={max_results}"
    )
    request = Request(
        search_url,
        headers={
            "User-Agent": "Mozilla/5.0 JobFinderAgent/0.1",
            "Accept": "application/json",
        },
    )

    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            raw_response = response.read().decode("utf-8", errors="replace")
    except HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {error.code}: {details}") from error
    except URLError as error:
        raise RuntimeError(str(error.reason)) from error
    except TimeoutError as error:
        raise RuntimeError("request timed out") from error

    try:
        response_data = json.loads(raw_response)
    except json.JSONDecodeError as error:
        raise RuntimeError("SerpAPI returned invalid JSON.") from error

    if "error" in response_data:
        raise RuntimeError(str(response_data["error"]))

    raw_results = response_data.get("organic_results", [])

    if not isinstance(raw_results, list):
        raise RuntimeError("SerpAPI response did not contain organic_results.")

    search_results = []

    for result in raw_results[:max_results]:
        if not isinstance(result, dict):
            continue

        title = str(result.get("title", "")).strip()
        url = str(result.get("link", "")).strip()
        snippet = str(result.get("snippet", "")).strip()

        if title and url:
            search_results.append(SearchResult(title=title, url=url, snippet=snippet))

    return search_results


def search_tavily(
    query: str,
    api_key: str,
    max_results: int = 5,
    timeout_seconds: int = 15,
) -> list[SearchResult]:
    request_body = json.dumps(
        {
            "query": query,
            "topic": "general",
            "search_depth": "basic",
            "max_results": max_results,
            "include_answer": False,
            "include_raw_content": False,
        }
    ).encode("utf-8")
    request = Request(
        "https://api.tavily.com/search",
        data=request_body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            raw_response = response.read().decode("utf-8", errors="replace")
    except HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {error.code}: {details}") from error
    except URLError as error:
        raise RuntimeError(str(error.reason)) from error
    except TimeoutError as error:
        raise RuntimeError("request timed out") from error

    try:
        response_data = json.loads(raw_response)
    except json.JSONDecodeError as error:
        raise RuntimeError("Tavily returned invalid JSON.") from error

    raw_results = response_data.get("results", [])

    if not isinstance(raw_results, list):
        raise RuntimeError("Tavily response did not contain a results list.")

    search_results = []

    for result in raw_results[:max_results]:
        if not isinstance(result, dict):
            continue

        title = str(result.get("title", "")).strip()
        url = str(result.get("url", "")).strip()
        snippet = str(result.get("content", "")).strip()

        if title and url:
            search_results.append(SearchResult(title=title, url=url, snippet=snippet))

    return search_results


class DuckDuckGoHtmlParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.results: list[SearchResult] = []
        self._current_title_parts: list[str] = []
        self._current_snippet_parts: list[str] = []
        self._current_url = ""
        self._is_reading_title = False
        self._is_reading_snippet = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_by_name = dict(attrs)
        class_name = attrs_by_name.get("class", "")

        if tag == "a" and "result__a" in class_name:
            self._is_reading_title = True
            self._current_title_parts = []
            self._current_url = clean_duckduckgo_url(attrs_by_name.get("href", ""))

        if "result__snippet" in class_name:
            self._is_reading_snippet = True
            self._current_snippet_parts = []

    def handle_data(self, data: str) -> None:
        if self._is_reading_title:
            self._current_title_parts.append(data.strip())

        if self._is_reading_snippet:
            self._current_snippet_parts.append(data.strip())

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._is_reading_title:
            self._is_reading_title = False
            title = " ".join(part for part in self._current_title_parts if part)

            if title and self._current_url:
                self.results.append(SearchResult(title=title, url=self._current_url, snippet=""))

        if self._is_reading_snippet and tag in {"a", "div"}:
            self._is_reading_snippet = False
            snippet = " ".join(part for part in self._current_snippet_parts if part)

            if snippet and self.results:
                self.results[-1].snippet = snippet


def clean_duckduckgo_url(url: str) -> str:
    if url.startswith("//"):
        url = "https:" + url

    parsed_url = urlparse(url)
    query_values = parse_qs(parsed_url.query)

    if "uddg" in query_values:
        return unquote(query_values["uddg"][0])

    return url


def search_duckduckgo(query: str, max_results: int = 5, timeout_seconds: int = 15) -> list[SearchResult]:
    encoded_query = quote_plus(query)
    search_url = f"https://html.duckduckgo.com/html/?q={encoded_query}"
    request = Request(
        search_url,
        headers={
            "User-Agent": "Mozilla/5.0 JobFinderAgent/0.1",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )

    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            html = response.read().decode("utf-8", errors="replace")
    except HTTPError as error:
        raise RuntimeError(f"Search request failed with HTTP {error.code}.") from error
    except URLError as error:
        raise RuntimeError(f"Search request failed: {error.reason}") from error
    except TimeoutError as error:
        raise RuntimeError("Search request timed out.") from error

    if "anomaly-modal" in html:
        raise RuntimeError("DuckDuckGo returned an automated-search challenge.")

    parser = DuckDuckGoHtmlParser()
    parser.feed(html)

    return parser.results[:max_results]
