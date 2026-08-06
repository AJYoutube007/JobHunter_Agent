"""Firecrawl search/scrape boundary; no portal-specific browser automation."""

from typing import Any
from urllib.parse import urlparse, urlunparse
from firecrawl.v2 import FirecrawlClient
from .config import get_settings
from .logging_config import get_logger

logger = get_logger(__name__)


def build_queries(keywords: list[str], locations: list[str], work_modes: list[str]) -> list[str]:
    place = " OR ".join(locations) if locations else ""
    mode = " OR ".join(work_modes)
    return [f'("{keyword}") jobs {place} ({mode})' for keyword in keywords]


def _dump(value: Any) -> dict[str, Any]:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return value if isinstance(value, dict) else {}


def _normalize_url(url: str) -> str:
    parsed = urlparse(url)
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", parsed.query, ""))


def _looks_like_listing_url(url: str) -> bool:
    parsed = urlparse(url)
    path = parsed.path.lower()
    query = parsed.query.lower()
    return any(
        token in path or token in query
        for token in (
            "/jobs/search",
            "/search",
            "currentjobid=",
            "origin=history",
            "keywords=",
            "filter=",
        )
    )


def _candidate_urls(record: dict[str, Any]) -> list[str]:
    candidates: list[str] = []
    for key in ("url", "sourceURL"):
        value = str(record.get(key) or "")
        if value:
            candidates.append(value)
    metadata = record.get("metadata")
    if isinstance(metadata, dict):
        for key in ("sourceURL", "url"):
            value = str(metadata.get(key) or "")
            if value:
                candidates.append(value)
    for link in record.get("links") or []:
        value = str(link or "")
        if value:
            candidates.append(value)
    return list(dict.fromkeys(candidates))


def _pick_canonical_url(record: dict[str, Any]) -> str:
    candidates = [_normalize_url(url) for url in _candidate_urls(record)]
    if not candidates:
        return ""
    for url in candidates:
        if not _looks_like_listing_url(url):
            return url
    return candidates[0]


def is_listing_url(url: str) -> bool:
    return _looks_like_listing_url(url)


def resolve_job_url(job_title: str, company: str, fallback_url: str) -> str:
    if fallback_url and not _looks_like_listing_url(fallback_url):
        return _normalize_url(fallback_url)

    settings = get_settings()
    if not settings.firecrawl_api_key:
        return _normalize_url(fallback_url)

    client = FirecrawlClient(api_key=settings.firecrawl_api_key)
    queries = [
        f'"{job_title}" "{company}"',
        f'"{job_title}" "{company}" apply',
        f'"{job_title}" "{company}" job',
    ]
    for query in queries:
        try:
            response = _dump(client.search(query, limit=5, scrape_options={"formats": ["markdown"]}))
        except Exception as exc:  # best effort URL refinement only
            logger.debug("Could not resolve posting URL for %s at %s: %s", job_title, company, exc)
            continue
        for item in response.get("web", []) + response.get("data", []):
            record = _dump(item)
            url = _pick_canonical_url(record)
            if url and not _looks_like_listing_url(url):
                return url
    return _normalize_url(fallback_url)


def search_and_scrape(keywords: list[str], locations: list[str], work_modes: list[str], limit: int) -> list[dict[str, str]]:
    settings = get_settings()
    if not settings.firecrawl_api_key:
        raise RuntimeError("FIRECRAWL_API_KEY is required unless demo_mode=true.")
    client = FirecrawlClient(api_key=settings.firecrawl_api_key)
    collected: dict[str, dict[str, str]] = {}
    per_query = max(1, limit // max(1, len(keywords)))
    for query in build_queries(keywords, locations, work_modes):
        response = _dump(client.search(query, limit=per_query, scrape_options={"formats": ["markdown"]}))
        for item in response.get("web", []) + response.get("data", []):
            record = _dump(item)
            source_url = str(record.get("url") or record.get("sourceURL") or "")
            url = _pick_canonical_url(record) or source_url
            markdown = str(record.get("markdown") or record.get("content") or record.get("description") or "")
            if url and url not in collected:
                collected[url] = {"url": url, "source_url": source_url, "markdown": markdown}
    for url, item in list(collected.items()):
        if not item["markdown"]:
            try:
                page = _dump(client.scrape(url, formats=["markdown"], only_main_content=True))
                item["markdown"] = str(page.get("markdown") or page.get("content") or "")
            except Exception as exc:  # one bad page should not discard the job search
                logger.warning("Could not scrape %s: %s", url, exc)
    return list(collected.values())[:limit]
