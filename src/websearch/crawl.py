"""Crawl4AI page extraction."""

from __future__ import annotations

import asyncio
from typing import Any

from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig
from crawl4ai.async_configs import CacheMode


def markdown_from_result(result: Any, limit: int) -> str:
    markdown = getattr(result, "markdown", None)
    text = ""
    if markdown is None:
        text = ""
    elif isinstance(markdown, str):
        text = markdown
    else:
        text = (
            getattr(markdown, "fit_markdown", None)
            or getattr(markdown, "raw_markdown", None)
            or str(markdown)
        )
    text = (text or "").strip()
    if len(text) > limit:
        return text[:limit].rstrip() + "\n\n[truncated]"
    return text


async def crawl_urls(urls: list[str], *, timeout: float, max_chars: int) -> list[dict[str, Any]]:
    if not urls:
        return []
    browser = BrowserConfig(headless=True, verbose=False)
    run = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        word_count_threshold=10,
        exclude_external_links=False,
        remove_overlay_elements=True,
        page_timeout=int(timeout * 1000),
    )
    pages: list[dict[str, Any]] = []
    async with AsyncWebCrawler(config=browser) as crawler:
        for url in urls:
            page: dict[str, Any] = {
                "url": url,
                "title": "",
                "markdown": "",
                "success": False,
                "status_code": None,
                "error": "",
            }
            try:
                result = await asyncio.wait_for(
                    crawler.arun(url=url, config=run),
                    timeout=timeout + 5,
                )
                page["success"] = bool(getattr(result, "success", False))
                page["status_code"] = getattr(result, "status_code", None)
                page["title"] = str(getattr(result, "title", "") or "")
                if page["success"]:
                    page["markdown"] = markdown_from_result(result, max_chars)
                else:
                    page["error"] = str(getattr(result, "error_message", "") or "crawl failed")
            except Exception as exc:  # noqa: BLE001
                page["error"] = str(exc)
            pages.append(page)
    return pages
