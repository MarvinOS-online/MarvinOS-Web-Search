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


def _flag(values: dict[str, str], key: str, default: str) -> bool:
    return _get(values, key, default).strip().lower() not in {"0", "false", "no", "off"}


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
    vision_timeout: float
    token_file: Path
    file_api_sock: str
    vision_slice_height: int
    vision_slice_overlap: int
    vision_max_slices: int
    max_visible_chars: int
    sources_file: Path
    candidate_window: int
    rank_sources: bool
    vision: bool

    def clamp_pages(self, requested: int | None) -> int:
        value = self.max_pages if requested is None else int(requested)
        return max(1, min(self.max_page_limit, value))

    def clamp_window(self, max_pages: int) -> int:
        return max(max_pages, min(50, self.candidate_window))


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
        crawl_timeout=float(_get(file_values, "MARVINOS_WEB_SEARCH_CRAWL_TIMEOUT", "60")),
        vision_timeout=float(_get(file_values, "MARVINOS_WEB_SEARCH_VISION_TIMEOUT", "240")),
        token_file=Path(
            _get(file_values, "MARVINOS_WEB_SEARCH_TOKEN_FILE", "/etc/marvinos/local-api.token")
        ),
        file_api_sock=_get(
            file_values, "MARVINOS_FILE_API_SOCK", "/run/marvinos/file-api.sock"
        ),
        vision_slice_height=int(_get(file_values, "MARVINOS_WEB_SEARCH_VISION_SLICE_HEIGHT", "1600")),
        vision_slice_overlap=int(_get(file_values, "MARVINOS_WEB_SEARCH_VISION_SLICE_OVERLAP", "80")),
        vision_max_slices=int(_get(file_values, "MARVINOS_WEB_SEARCH_VISION_MAX_SLICES", "16")),
        max_visible_chars=int(_get(file_values, "MARVINOS_WEB_SEARCH_MAX_VISIBLE_CHARS", "12000")),
        sources_file=Path(
            _get(
                file_values,
                "MARVINOS_WEB_SEARCH_SOURCES_FILE",
                "/etc/marvinos/web-search/sources.json",
            )
        ),
        candidate_window=int(_get(file_values, "MARVINOS_WEB_SEARCH_CANDIDATE_WINDOW", "20")),
        rank_sources=_flag(file_values, "MARVINOS_WEB_SEARCH_RANK_SOURCES", "1"),
        vision=_flag(file_values, "MARVINOS_WEB_SEARCH_VISION", "0"),
    )
