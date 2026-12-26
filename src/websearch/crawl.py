"""Crawl4AI page extraction and full-page Chromium render."""

from __future__ import annotations

import asyncio
import base64
from datetime import datetime, timezone
from typing import Any

from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig
from crawl4ai.async_configs import CacheMode

# Strip alt text, hide CSS-invisible nodes, then return rendered innerText.
# Crawl4AI wraps this script in an async function, so the body uses return.
VISIBLE_TEXT_JS = """
const stripAlt = (root) => {
  if (!root || !root.querySelectorAll) return;
  root.querySelectorAll("[alt]").forEach((el) => el.removeAttribute("alt"));
  root.querySelectorAll("*").forEach((el) => {
    if (el.shadowRoot) stripAlt(el.shadowRoot);
  });
};
stripAlt(document);
document.querySelectorAll("iframe").forEach((frame) => {
  try {
    if (frame.contentDocument) stripAlt(frame.contentDocument);
  } catch (err) {}
});

const parseRgb = (value) => {
  const match = String(value || "").match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([0-9.]+))?\\)/i);
  if (!match) return null;
  return {
    r: Number(match[1]),
    g: Number(match[2]),
    b: Number(match[3]),
    a: match[4] === undefined ? 1 : Number(match[4]),
  };
};
const sameColor = (left, right) =>
  left && right && left.r === right.r && left.g === right.g && left.b === right.b;
const effectiveBg = (el) => {
  let node = el;
  while (node && node.nodeType === 1) {
    const bg = parseRgb(getComputedStyle(node).backgroundColor);
    if (bg && bg.a > 0) return bg;
    node = node.parentElement;
  }
  return { r: 255, g: 255, b: 255, a: 1 };
};
const hasDirectText = (el) =>
  Array.from(el.childNodes).some(
    (node) => node.nodeType === 3 && String(node.textContent || "").trim()
  );
const isHidden = (el) => {
  if (!(el instanceof Element) || el === document.body || el === document.documentElement) {
    return false;
  }
  const style = getComputedStyle(el);
  if (style.display === "none" || style.visibility === "hidden" || style.visibility === "collapse") {
    return true;
  }
  if (parseFloat(style.opacity || "1") === 0) return true;
  if (parseFloat(style.fontSize || "16") === 0) return true;
  if (el.getAttribute("aria-hidden") === "true" || el.hasAttribute("hidden")) return true;
  if (typeof el.checkVisibility === "function") {
    try {
      if (!el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) return true;
    } catch (err) {}
  }
  if (hasDirectText(el)) {
    const color = parseRgb(style.color);
    if (color && color.a === 0) return true;
    if (color && sameColor(color, effectiveBg(el))) return true;
  }
  const clip = style.clip;
  if (clip && clip !== "auto" && /rect\\(\\s*0/.test(clip)) return true;
  return false;
};
const hidden = [];
const hideTree = (root) => {
  if (!root || !root.querySelectorAll) return;
  root.querySelectorAll("*").forEach((el) => {
    if (isHidden(el)) {
      hidden.push([el, el.getAttribute("style")]);
      el.style.setProperty("display", "none", "important");
    } else if (el.shadowRoot) {
      hideTree(el.shadowRoot);
    }
  });
};
hideTree(document);
const text = document.body && document.body.innerText ? document.body.innerText : "";
hidden.forEach(([el, style]) => {
  if (style === null) el.removeAttribute("style");
  else el.setAttribute("style", style);
});
return text;
"""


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


def page_title(result: Any) -> str:
    title = str(getattr(result, "title", "") or "").strip()
    if title:
        return title
    metadata = getattr(result, "metadata", None) or {}
    if isinstance(metadata, dict):
        return str(metadata.get("title") or "").strip()
    return ""


def _meta_text(metadata: dict[str, Any], keys: tuple[str, ...]) -> str:
    for key in keys:
        value = metadata.get(key)
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return ""


def page_author(result: Any) -> str:
    metadata = getattr(result, "metadata", None) or {}
    if not isinstance(metadata, dict):
        return ""
    return _meta_text(
        metadata,
        ("author", "article:author", "og:article:author", "citation_author"),
    )


def page_published(result: Any) -> str:
    metadata = getattr(result, "metadata", None) or {}
    if not isinstance(metadata, dict):
        return ""
    return _meta_text(
        metadata,
        (
            "article:published_time",
            "og:article:published_time",
            "published",
            "date",
            "citation_publication_date",
            "article:modified_time",
            "og:updated_time",
        ),
    )


def retrieved_at() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def clip_text(text: str, limit: int) -> str:
    value = (text or "").strip()
    if len(value) > limit:
        return value[:limit].rstrip() + "\n\n[truncated]"
    return value


def visible_from_result(result: Any, limit: int) -> str:
    payload = getattr(result, "js_execution_result", None) or {}
    rows = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or not rows:
        return ""
    first = rows[0]
    if isinstance(first, str):
        return clip_text(first, limit)
    return ""


def screenshot_png(result: Any) -> bytes:
    shot = getattr(result, "screenshot", None) or ""
    if not shot:
        return b""
    if isinstance(shot, bytes):
        return shot
    text = str(shot)
    if "," in text and text.strip().startswith("data:"):
        text = text.split(",", 1)[1]
    return base64.b64decode(text)


def empty_page(url: str) -> dict[str, Any]:
    return {
        "url": url,
        "title": "",
        "markdown": "",
        "visible_text": "",
        "screenshot_png": b"",
        "success": False,
        "status_code": None,
        "error": "",
        "author": "",
        "published": "",
        "retrieved_at": retrieved_at(),
    }


def fill_page(
    page: dict[str, Any],
    result: Any,
    *,
    max_chars: int,
    max_visible_chars: int,
    screenshot: bool,
) -> None:
    page["success"] = bool(getattr(result, "success", False))
    page["status_code"] = getattr(result, "status_code", None)
    page["title"] = page_title(result)
    page["author"] = page_author(result)
    page["published"] = page_published(result)
    page["retrieved_at"] = retrieved_at()
    page["visible_text"] = visible_from_result(result, max_visible_chars)
    page["screenshot_png"] = screenshot_png(result) if screenshot else b""
    error = str(getattr(result, "error_message", "") or "")
    recovered = markdown_from_result(result, max_chars)
    # Crawl4AI treats short legitimate pages as anti-bot blocks.
    if (
        not page["success"]
        and "minimal_text on small page" in error
        and (page["visible_text"] or recovered or page["screenshot_png"])
    ):
        page["success"] = True
        error = ""
    if page["success"]:
        page["markdown"] = recovered
        if screenshot and not page["screenshot_png"]:
            page["error"] = "full-page screenshot missing"
    else:
        page["error"] = error or "crawl failed"


async def crawl_one(
    crawler: AsyncWebCrawler,
    url: str,
    run: CrawlerRunConfig,
    *,
    timeout: float,
    max_chars: int,
    max_visible_chars: int,
    screenshot: bool,
) -> dict[str, Any]:
    page = empty_page(url)
    try:
        result = await asyncio.wait_for(
            crawler.arun(url=url, config=run),
            timeout=timeout + 15,
        )
        fill_page(
            page,
            result,
            max_chars=max_chars,
            max_visible_chars=max_visible_chars,
            screenshot=screenshot,
        )
    except Exception as exc:  # noqa: BLE001
        page["error"] = str(exc)
    return page


async def crawl_urls(
    urls: list[str],
    *,
    timeout: float,
    max_chars: int,
    max_visible_chars: int,
    screenshot: bool = False,
) -> list[dict[str, Any]]:
    if not urls:
        return []
    # Fresh headless Chromium session, equivalent to a private window.
    # Leave the Playwright channel empty so launch uses the headless-shell
    # slot. Setup points that slot at Debian Chromium.
    browser = BrowserConfig(
        headless=True,
        verbose=False,
        viewport_width=1280,
        viewport_height=900,
    )
    browser.chrome_channel = ""
    browser.channel = ""
    run = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        word_count_threshold=10,
        exclude_external_links=False,
        remove_overlay_elements=True,
        remove_consent_popups=True,
        scan_full_page=True,
        max_scroll_steps=24,
        scroll_delay=0.05,
        screenshot=screenshot,
        force_viewport_screenshot=False,
        js_code=VISIBLE_TEXT_JS,
        page_timeout=int(timeout * 1000),
    )
    async with AsyncWebCrawler(config=browser) as crawler:
        pages = await asyncio.gather(
            *[
                crawl_one(
                    crawler,
                    url,
                    run,
                    timeout=timeout,
                    max_chars=max_chars,
                    max_visible_chars=max_visible_chars,
                    screenshot=screenshot,
                )
                for url in urls
            ]
        )
    return list(pages)
