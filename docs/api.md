# MarvinOS web-search API

Host-local research API for MarvinOS. SearXNG finds websites on the open web.
A curated source catalog labels each hit and gives a modest ranking preference
to primary and editorial publishers. Community sources stay available as
experience or opinion. Crawl4AI visits the selected pages in a fresh headless
Debian Chromium session, dismisses cookie consent, strips image `alt` text, scrolls
the page, and extracts cleaned markdown plus the text a person can see on the
rendered page. Optional File API `/llm/vision` can replace that visible text
when `MARVINOS_WEB_SEARCH_VISION=1`. One `POST /web/research` call returns
both, ready for an LLM.

Apps should call File API `/web/*` facades on
`unix:///run/marvinos/file-api.sock`. A local process on the same MarvinOS host
may also call this loopback API.

Do not open SearXNG, Crawl4AI, or this API from another machine. Do not add a
LAN port. Do not put the local API token in a browser, URL, or shared config.

## Runtime

| Item | Value |
|---|---|
| Package | `marvinos-web-search` |
| Orchestrator | `http://127.0.0.1:8093` |
| SearXNG | `http://127.0.0.1:8888` |
| Units | `marvinos-web-search.target`, `marvinos-searxng.service`, `marvinos-web-search.service` |
| Settings | `/etc/marvinos/web-search.env` |
| Source catalog | `/etc/marvinos/web-search/sources.json` |
| Token file | `/etc/marvinos/local-api.token` |
| Token header | `x-marvinos-token` or `Authorization: Bearer` |

Both listeners bind to loopback only. Runtime search needs outbound internet.

`GET /web/health` is open on loopback. `POST /web/research` requires the local
API token when `/etc/marvinos/local-api.token` exists.

Query-string tokens are rejected. Send the token in a header.

## Timeouts and limits

Defaults from `/etc/marvinos/web-search.env`:

| Setting | Default |
|---|---|
| Search timeout | 20 seconds |
| Crawl timeout per page | 60 seconds |
| Vision | off |
| Vision timeout per page | 240 seconds |
| Vision slices per page | 16 |
| Default `max_pages` | 3 |
| `max_pages` range | 1–8 |
| Markdown cap per page | 12,000 characters |
| Visible-text cap per page | 12,000 characters |
| Candidate window | 20 hits |
| Source ranking | on |

A default research call usually finishes in under a minute. Allow longer on
slow sites. If vision is enabled, each full-page screenshot is read in
overlapping slices and a client should allow at least 900 seconds. Health
should return in a few seconds.

## `GET /web/health`

No token required. Reports whether SearXNG and Crawl4AI are ready.

```json
{
  "ok": true,
  "searxng": true,
  "crawl4ai": true,
  "catalog": true,
  "bind": "127.0.0.1:8093",
  "searxng_url": "http://127.0.0.1:8888",
  "error": ""
}
```

| Field | Meaning |
|---|---|
| `ok` | `true` when SearXNG answers `/healthz` and Crawl4AI/Playwright import |
| `searxng` | SearXNG loopback health |
| `crawl4ai` | Crawl4AI runtime import |
| `catalog` | `true` when the source catalog loaded |
| `bind` | Orchestrator listen address |
| `searxng_url` | Loopback SearXNG URL used by the orchestrator |
| `error` | Crawl4AI import error, otherwise empty |

Call health before research. If `ok` is false, research will fail.

## `POST /web/research`

Search the open web, label and rank a candidate window, then crawl the
selected hits in parallel. Ranking prefers primary and editorial sources, then
specialist sources. Community and unlisted sources keep their SearXNG
relevance and get no ranking boost. Selected pages prefer distinct hosts when
the window allows it. A missing catalog does not stop search; hits then stay
in SearXNG order and use `unlisted` labels, except unlisted government hosts,
which default to `primary`.

Headers:

```http
Content-Type: application/json
x-marvinos-token: <local API token>
```

Body:

```json
{
  "query": "debian trixie searxng",
  "max_pages": 3
}
```

| Field | Required | Meaning |
|---|---|---|
| `query` | yes | Search text. Leading and trailing space is stripped. |
| `max_pages` | no | How many unique HTTP(S) hits to crawl. Default 3, clamped to 1–8. |

Success:

```json
{
  "ok": true,
  "query": "debian trixie searxng",
  "max_pages": 3,
  "results": [
    {
      "title": "Debian \"trixie\" Release Information",
      "url": "https://www.debian.org/releases/trixie/",
      "snippet": "…",
      "engine": "duckduckgo",
      "engines": ["duckduckgo"],
      "score": 1.0,
      "source_name": "Debian",
      "source_tier": "primary",
      "source_kind": "documentation",
      "source_category": "tech",
      "catalogued": true
    }
  ],
  "pages": [
    {
      "url": "https://www.debian.org/releases/trixie/",
      "title": "Debian -- Debian \"trixie\" Release Information",
      "markdown": "…",
      "visible_text": "…",
      "success": true,
      "status_code": 200,
      "error": "",
      "vision_error": "",
      "screenshot_slices": 0,
      "source_name": "Debian",
      "source_tier": "primary",
      "source_kind": "documentation",
      "source_category": "tech",
      "catalogued": true,
      "author": "",
      "published": "",
      "retrieved_at": "2026-12-25T12:00:00+00:00"
    }
  ],
  "candidates": []
}
```

### `results[]`

Selected hits that were crawled, de-duplicated by URL. `pages[i]` matches
`results[i]`. Only `http` and `https` URLs are kept.

| Field | Meaning |
|---|---|
| `title` | Result title |
| `url` | Page URL |
| `snippet` | SearXNG snippet |
| `engine` | Winning engine name |
| `engines` | Engines that returned the hit |
| `score` | SearXNG score, or `null` |
| `source_name` | Catalog name, government host, or bare host |
| `source_tier` | `primary`, `editorial`, `specialist`, `community`, or `unlisted` |
| `source_kind` | Catalog kind such as `government`, `publisher`, or `forum` |
| `source_category` | Catalog topic such as `health` or `tech` |
| `catalogued` | `true` when the host matched a catalog row |

### `pages[]`

One Crawl4AI result per selected hit, in the same order as `results`. Pages
are crawled in parallel, then returned in that same order.

| Field | Meaning |
|---|---|
| `url` | Crawled URL |
| `title` | Page title when Crawl4AI found one |
| `markdown` | Cleaned markdown from the rendered HTML, truncated at the per-page cap |
| `visible_text` | Rendered Chromium text a person can see, truncated at the per-page cap. Replaced by vision text when vision is enabled and succeeds. |
| `success` | `true` when the crawl succeeded |
| `status_code` | HTTP status from the crawl, or `null` |
| `error` | Failure text when `success` is `false` |
| `vision_error` | Vision failure text, otherwise empty |
| `screenshot_slices` | Number of screenshot slices sent to vision, or `0` when vision is off |
| `source_name` | Same source label as the matching result |
| `source_tier` | Same source tier as the matching result |
| `source_kind` | Same source kind as the matching result |
| `source_category` | Same source category as the matching result |
| `catalogued` | Same catalog match flag as the matching result |
| `author` | Page author from crawl metadata when present, otherwise empty |
| `published` | Publication or update time from crawl metadata when present, otherwise empty |
| `retrieved_at` | UTC time the page was crawled |

### `candidates[]`

Labeled hits from the candidate window that were not crawled. Same fields as
`results[]`. Empty when every candidate was crawled.

A failed crawl still returns the matching search hit. `pages[].markdown` and
`pages[].visible_text` are empty and `error` is set. Truncated markdown or
visible text ends with `[truncated]`. Prefer `visible_text` when the answer
must match what a person can see on the page. Image `alt` text is removed
before extraction. `markdown` can still include hidden DOM text, comments,
and other content that is not on screen.

If SearXNG returns no usable URLs, `results`, `pages`, and `candidates` are
empty and `ok` is still `true`. Treat `community` sources as experience or
opinion unless a stronger source agrees. Prefer `primary` and `editorial`
sources for factual claims.

## Errors

Application errors use `{ "detail": "..." }`. A 422 validation error uses
FastAPI's `{ "detail": [ ... ] }` list.

| Status | When |
|---|---|
| 400 | `query` is empty after stripping |
| 401 | Missing or wrong local API token |
| 422 | Body is not JSON, or `query` is missing |
| 502 | SearXNG search failed |
| 503 | SearXNG is not ready |

## curl

```bash
curl -sS http://127.0.0.1:8093/web/health

TOKEN="$(tr -d ' \t\r\n' </etc/marvinos/local-api.token)"
curl -sS --max-time 120 \
  -H "x-marvinos-token: ${TOKEN}" \
  -H 'Content-Type: application/json' \
  -d '{"query":"debian trixie","max_pages":2}' \
  http://127.0.0.1:8093/web/research
```

## Python

```python
import json
import urllib.request
from pathlib import Path

token = Path("/etc/marvinos/local-api.token").read_text(encoding="utf-8").strip()
health = json.load(urllib.request.urlopen("http://127.0.0.1:8093/web/health", timeout=20))
if not health.get("ok"):
    raise SystemExit(health)

req = urllib.request.Request(
    "http://127.0.0.1:8093/web/research",
    data=json.dumps({"query": "debian trixie", "max_pages": 2}).encode(),
    headers={
        "Content-Type": "application/json",
        "x-marvinos-token": token,
    },
    method="POST",
)
with urllib.request.urlopen(req, timeout=120) as response:
    result = json.load(response)

for page in result["pages"]:
    print(page["url"])
    print(page["visible_text"][:500] or page["markdown"][:500])
```

## CLI

```bash
marvinos-web-search health
marvinos-web-search research "debian trixie" 2
```

The CLI reads `/etc/marvinos/web-search.env` and the local API token, then
calls the same loopback routes.

## File API

AIFS File API proxies these routes on the Unix socket:

| App call | File API path | Backend |
|---|---|---|
| Web health | `GET /web/health` | `GET http://127.0.0.1:8093/web/health` |
| Web research | `POST /web/research` | `POST http://127.0.0.1:8093/web/research` |

Use the same File API auth as Search and `/llm/*`: local API token plus
Unix-socket desktop identity. Desktop clients should call File API, not
SearXNG, Crawl4AI, or port 8093.

## Do not

- Open SearXNG `:8888`, Crawl4AI, or this API from another machine
- Call these routes from Chat, Voice, or Files; those apps should use File API `/web/*`
- Add a LAN port for web search
- Put the local API token in a URL
- Treat SearXNG HTML or Crawl4AI internals as the MarvinOS app contract
