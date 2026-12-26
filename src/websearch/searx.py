"""SearXNG JSON client."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

import httpx


def searxng_health(base_url: str, timeout: float) -> bool:
    try:
        response = httpx.get(f"{base_url}/healthz", timeout=timeout)
        return response.status_code == 200
    except httpx.HTTPError:
        return False


def search(base_url: str, query: str, timeout: float) -> dict[str, Any]:
    response = httpx.get(
        f"{base_url}/search",
        params={"q": query, "format": "json"},
        timeout=timeout,
        headers={"Accept": "application/json"},
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("SearXNG returned a non-object JSON body")
    return payload


def usable_http_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def collect_hits(payload: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in payload.get("results") or []:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        if not usable_http_url(url) or url in seen:
            continue
        seen.add(url)
        hits.append(
            {
                "title": str(item.get("title") or "").strip(),
                "url": url,
                "snippet": str(item.get("content") or item.get("snippet") or "").strip(),
                "engine": str(item.get("engine") or ""),
                "engines": item.get("engines") or [],
                "score": item.get("score"),
            }
        )
        if len(hits) >= limit:
            break
    return hits


def pick_hits(payload: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    return collect_hits(payload, limit)
