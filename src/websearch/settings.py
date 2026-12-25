"""Load host-local web-search settings."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _env_file_values(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _get(values: dict[str, str], key: str, default: str) -> str:
    return os.environ.get(key) or values.get(key) or default


@dataclass(frozen=True)
class Settings:
    bind: str
    port: int
    searxng_url: str
    max_pages: int
    max_page_limit: int
    max_markdown_chars: int
    search_timeout: float
    crawl_timeout: float
    token_file: Path

    def clamp_pages(self, requested: int | None) -> int:
        value = self.max_pages if requested is None else int(requested)
        return max(1, min(self.max_page_limit, value))


def load_settings() -> Settings:
    file_values = _env_file_values(Path("/etc/marvinos/web-search.env"))
    return Settings(
        bind=_get(file_values, "MARVINOS_WEB_SEARCH_BIND", "127.0.0.1"),
        port=int(_get(file_values, "MARVINOS_WEB_SEARCH_PORT", "8093")),
        searxng_url=_get(file_values, "MARVINOS_SEARXNG_URL", "http://127.0.0.1:8888").rstrip("/"),
        max_pages=int(_get(file_values, "MARVINOS_WEB_SEARCH_MAX_PAGES", "3")),
        max_page_limit=int(_get(file_values, "MARVINOS_WEB_SEARCH_MAX_PAGE_LIMIT", "8")),
        max_markdown_chars=int(_get(file_values, "MARVINOS_WEB_SEARCH_MAX_MARKDOWN_CHARS", "12000")),
        search_timeout=float(_get(file_values, "MARVINOS_WEB_SEARCH_SEARCH_TIMEOUT", "20")),
        crawl_timeout=float(_get(file_values, "MARVINOS_WEB_SEARCH_CRAWL_TIMEOUT", "45")),
        token_file=Path(
            _get(file_values, "MARVINOS_WEB_SEARCH_TOKEN_FILE", "/etc/marvinos/local-api.token")
        ),
    )
