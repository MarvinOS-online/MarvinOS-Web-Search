"""Host-local web research API."""

from __future__ import annotations

from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from websearch.auth import require_local_token
from websearch.crawl import crawl_urls
from websearch.searx import pick_hits, search, searxng_health
from websearch.settings import Settings, load_settings

app = FastAPI(title="MarvinOS Web Search", docs_url=None, redoc_url=None)


class ResearchRequest(BaseModel):
    query: str = Field(min_length=1)
    max_pages: int | None = None


def settings_dep() -> Settings:
    return load_settings()


def token_guard(request: Request, settings: Settings = Depends(settings_dep)) -> None:
    require_local_token(
        request,
        settings.token_file,
        request.headers.get("x-marvinos-token"),
        request.headers.get("authorization"),
    )


@app.get("/web/health")
def health(settings: Settings = Depends(settings_dep)) -> dict[str, Any]:
    searx_ok = searxng_health(settings.searxng_url, timeout=5)
    crawl_ok = True
    crawl_error = ""
    try:
        import crawl4ai  # noqa: F401
        from playwright.sync_api import sync_playwright  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        crawl_ok = False
        crawl_error = str(exc)
    return {
        "ok": bool(searx_ok and crawl_ok),
        "searxng": searx_ok,
        "crawl4ai": crawl_ok,
        "bind": f"{settings.bind}:{settings.port}",
        "searxng_url": settings.searxng_url,
        "error": crawl_error,
    }


@app.post("/web/research")
async def research(
    body: ResearchRequest,
    settings: Settings = Depends(settings_dep),
    _: None = Depends(token_guard),
) -> dict[str, Any]:
    query = body.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="query is required")
    max_pages = settings.clamp_pages(body.max_pages)
    if not searxng_health(settings.searxng_url, timeout=5):
        raise HTTPException(status_code=503, detail="SearXNG is not ready")
    try:
        payload = search(settings.searxng_url, query, timeout=settings.search_timeout)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"SearXNG search failed: {exc}") from exc

    hits = pick_hits(payload, max_pages)
    pages = await crawl_urls(
        [hit["url"] for hit in hits],
        timeout=settings.crawl_timeout,
        max_chars=settings.max_markdown_chars,
    )
    return {
        "ok": True,
        "query": query,
        "max_pages": max_pages,
        "results": hits,
        "pages": pages,
    }
