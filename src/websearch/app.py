"""Host-local web research API."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from websearch.auth import read_token, require_local_token
from websearch.crawl import crawl_urls
from websearch.searx import collect_hits, search, searxng_health
from websearch.settings import Settings, load_settings
from websearch.sources import apply_label, load_catalog, rank_hits, select_hits
from websearch.vision import read_visible_text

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
        chromium = "/usr/bin/chromium"
        if not Path(chromium).is_file():
            raise RuntimeError("Debian Chromium is missing at /usr/bin/chromium")
    except Exception as exc:  # noqa: BLE001
        crawl_ok = False
        crawl_error = str(exc)
    catalog = load_catalog(settings.sources_file)
    return {
        "ok": bool(searx_ok and crawl_ok),
        "searxng": searx_ok,
        "crawl4ai": crawl_ok,
        "catalog": catalog.loaded,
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

    catalog = load_catalog(settings.sources_file)
    window = settings.clamp_window(max_pages)
    labeled = [
        apply_label(hit, catalog)
        for hit in collect_hits(payload, window)
    ]
    ranking = bool(settings.rank_sources and catalog.loaded)
    ranked = rank_hits(labeled, ranking=ranking, catalog_loaded=catalog.loaded)
    hits, candidates = select_hits(ranked, max_pages, diversify=ranking)
    pages = await crawl_urls(
        [hit["url"] for hit in hits],
        timeout=settings.crawl_timeout,
        max_chars=settings.max_markdown_chars,
        max_visible_chars=settings.max_visible_chars,
        screenshot=settings.vision,
    )
    token = read_token(settings.token_file) if settings.vision else ""
    public_pages: list[dict[str, Any]] = []
    source_fields = (
        "source_name",
        "source_tier",
        "source_kind",
        "source_category",
        "catalogued",
    )
    for hit, page in zip(hits, pages):
        for field in source_fields:
            page[field] = hit.get(field)
    for page in pages:
        visible = str(page.get("visible_text") or "")
        vision_error = ""
        slice_count = 0
        png = page.pop("screenshot_png", b"") or b""
        if settings.vision and page.get("success") and png:
            try:
                vision = await asyncio.to_thread(
                    read_visible_text,
                    png,
                    socket_path=settings.file_api_sock,
                    token=token,
                    timeout=settings.vision_timeout,
                    slice_height=settings.vision_slice_height,
                    overlap=settings.vision_slice_overlap,
                    max_slices=settings.vision_max_slices,
                )
                vision_text = str(vision.get("visible_text") or "")
                slice_count = int(vision.get("slice_count") or 0)
                if vision.get("truncated_slices"):
                    vision_text = (vision_text + "\n\n[truncated]").strip()
                elif len(vision_text) > settings.max_visible_chars:
                    vision_text = (
                        vision_text[: settings.max_visible_chars].rstrip() + "\n\n[truncated]"
                    )
                if vision_text:
                    visible = vision_text
            except Exception as exc:  # noqa: BLE001
                vision_error = str(exc)
        elif settings.vision and page.get("success"):
            vision_error = page.get("error") or "full-page screenshot missing"
        page["visible_text"] = visible
        page["vision_error"] = vision_error
        page["screenshot_slices"] = slice_count
        public_pages.append(page)
    return {
        "ok": True,
        "query": query,
        "max_pages": max_pages,
        "results": hits,
        "pages": public_pages,
        "candidates": candidates,
    }
