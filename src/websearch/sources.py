"""Curated source catalog, domain labels, and modest ranking."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

PACKAGE_CATALOG = Path("/usr/lib/marvinos-web-search/config/sources.json")
TIER_BONUS = {
    "primary": 3.0,
    "editorial": 2.0,
    "specialist": 1.0,
    "community": 0.0,
    "unlisted": 0.0,
}
UNLISTED = {
    "source_name": "",
    "source_tier": "unlisted",
    "source_kind": "",
    "source_category": "",
    "catalogued": False,
}


@dataclass
class Catalog:
    loaded: bool
    path: str
    by_domain: dict[str, dict[str, Any]] = field(default_factory=dict)
    error: str = ""


def normalize_host(value: str) -> str:
    text = (value or "").strip().lower()
    if "://" in text:
        text = urlparse(text).hostname or ""
    text = text.split("@")[-1]
    text = text.split(":")[0]
    if text.startswith("www."):
        text = text[4:]
    return text.strip(".")


def host_chain(host: str) -> list[str]:
    labels = [part for part in normalize_host(host).split(".") if part]
    chain: list[str] = []
    for index in range(len(labels) - 1):
        chain.append(".".join(labels[index:]))
    return chain


def is_government_host(host: str) -> bool:
    name = normalize_host(host)
    return name.endswith(".gov") or name.endswith(".gov.uk") or name.endswith(".mil")


def _empty_catalog(path: Path, error: str) -> Catalog:
    return Catalog(loaded=False, path=str(path), error=error)


def load_catalog(path: Path | str) -> Catalog:
    requested = Path(path)
    candidates = [requested]
    if requested != PACKAGE_CATALOG:
        candidates.append(PACKAGE_CATALOG)
    last_error = "source catalog missing"
    for candidate in candidates:
        if not candidate.is_file():
            last_error = f"source catalog missing: {candidate}"
            continue
        try:
            payload = json.loads(candidate.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            last_error = f"source catalog unreadable: {exc}"
            continue
        rows = payload.get("sources") if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            last_error = "source catalog has no sources list"
            continue
        by_domain: dict[str, dict[str, Any]] = {}
        for row in rows:
            if not isinstance(row, dict):
                continue
            domain = normalize_host(str(row.get("domain") or ""))
            if not domain:
                continue
            by_domain[domain] = {
                "source_name": str(row.get("name") or "").strip(),
                "source_tier": str(row.get("tier") or "unlisted").strip() or "unlisted",
                "source_kind": str(row.get("kind") or "").strip(),
                "source_category": str(row.get("category") or "").strip(),
                "catalogued": True,
            }
        if not by_domain:
            last_error = "source catalog is empty"
            continue
        return Catalog(loaded=True, path=str(candidate), by_domain=by_domain)
    return _empty_catalog(requested, last_error)


def label_host(host: str, catalog: Catalog) -> dict[str, Any]:
    name = normalize_host(host)
    if catalog.loaded:
        for candidate in host_chain(name):
            row = catalog.by_domain.get(candidate)
            if row:
                return dict(row)
    if is_government_host(name):
        return {
            "source_name": name,
            "source_tier": "primary",
            "source_kind": "government",
            "source_category": "",
            "catalogued": False,
        }
    label = dict(UNLISTED)
    if name:
        label["source_name"] = name
    return label


def label_url(url: str, catalog: Catalog) -> dict[str, Any]:
    return label_host(normalize_host(url), catalog)


def apply_label(hit: dict[str, Any], catalog: Catalog) -> dict[str, Any]:
    labeled = dict(hit)
    labeled.update(label_url(str(hit.get("url") or ""), catalog))
    return labeled


def hit_host(hit: dict[str, Any]) -> str:
    return normalize_host(str(hit.get("url") or ""))


def rank_hits(
    hits: list[dict[str, Any]],
    *,
    ranking: bool,
    catalog_loaded: bool,
) -> list[dict[str, Any]]:
    window = max(len(hits), 1)
    scored: list[tuple[float, int, dict[str, Any]]] = []
    for index, hit in enumerate(hits):
        bonus = 0.0
        if ranking and catalog_loaded:
            bonus = TIER_BONUS.get(str(hit.get("source_tier") or "unlisted"), 0.0)
        score = float(window - index) + bonus
        scored.append((score, index, hit))
    if ranking and catalog_loaded:
        scored.sort(key=lambda item: (-item[0], item[1]))
    return [item[2] for item in scored]


def select_hits(
    ranked: list[dict[str, Any]],
    limit: int,
    *,
    diversify: bool,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if limit <= 0:
        return [], list(ranked)
    if not diversify:
        return ranked[:limit], ranked[limit:]
    selected: list[dict[str, Any]] = []
    selected_urls: set[str] = set()
    seen_hosts: set[str] = set()
    for hit in ranked:
        host = hit_host(hit)
        url = str(hit.get("url") or "")
        if host in seen_hosts:
            continue
        selected.append(hit)
        selected_urls.add(url)
        seen_hosts.add(host)
        if len(selected) >= limit:
            break
    if len(selected) < limit:
        for hit in ranked:
            url = str(hit.get("url") or "")
            if url in selected_urls:
                continue
            selected.append(hit)
            selected_urls.add(url)
            if len(selected) >= limit:
                break
    leftover = [hit for hit in ranked if str(hit.get("url") or "") not in selected_urls]
    return selected, leftover
