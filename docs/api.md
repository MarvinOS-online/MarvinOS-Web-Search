# MarvinOS web-search API

Host-local research API for MarvinOS. SearXNG finds websites. Crawl4AI visits
those pages and extracts cleaned markdown. One `POST /web/research` call
returns both, ready for an LLM.

Apps should later call File API `/web/*` facades on
`unix:///run/marvinos/file-api.sock`. Until AIFS ships those facades, a local
process on the same MarvinOS host may call this loopback API.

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
| Crawl timeout per page | 45 seconds |
| Default `max_pages` | 3 |
| `max_pages` range | 1–8 |
| Markdown cap per page | 12,000 characters |

A client waiting for research should allow at least 180 seconds. Health should
return in a few seconds.

## `GET /web/health`

No token required. Reports whether SearXNG and Crawl4AI are ready.

```json
{
  "ok": true,
  "searxng": true,
  "crawl4ai": true,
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
| `bind` | Orchestrator listen address |
| `searxng_url` | Loopback SearXNG URL used by the orchestrator |
| `error` | Crawl4AI import error, otherwise empty |

Call health before research. If `ok` is false, research will fail.

## `POST /web/research`

Search, then crawl the top hits.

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
      "score": 1.0
    }
  ],
  "pages": [
    {
      "url": "https://www.debian.org/releases/trixie/",
      "title": "Debian -- Debian \"trixie\" Release Information",
      "markdown": "…",
      "success": true,
      "status_code": 200,
      "error": ""
    }
  ]
}
```

### `results[]`

SearXNG hits, de-duplicated by URL, in SearXNG order. Only `http` and `https`
URLs are kept.

| Field | Meaning |
|---|---|
| `title` | Result title |
| `url` | Page URL |
| `snippet` | SearXNG snippet |
| `engine` | Winning engine name |
| `engines` | Engines that returned the hit |
| `score` | SearXNG score, or `null` |

### `pages[]`

One Crawl4AI result per selected hit, in the same order as `results`.

| Field | Meaning |
|---|---|
| `url` | Crawled URL |
| `title` | Page title when Crawl4AI found one |
| `markdown` | Cleaned markdown, truncated at the per-page cap |
| `success` | `true` when the crawl succeeded |
| `status_code` | HTTP status from the crawl, or `null` |
| `error` | Failure text when `success` is `false` |

A failed crawl still returns the matching search hit. `pages[].markdown` is
empty and `error` is set. Truncated markdown ends with `[truncated]`.

If SearXNG returns no usable URLs, `results` and `pages` are empty and `ok` is
still `true`.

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
curl -sS --max-time 180 \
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
with urllib.request.urlopen(req, timeout=180) as response:
    result = json.load(response)

for page in result["pages"]:
    print(page["url"])
    print(page["markdown"][:500])
```

## CLI

```bash
marvinos-web-search health
marvinos-web-search research "debian trixie" 2
```

The CLI reads `/etc/marvinos/web-search.env` and the local API token, then
calls the same loopback routes.

## File API later

AIFS File API should proxy these routes on the Unix socket:

| App call | File API path | Backend |
|---|---|---|
| Web health | `GET /web/health` | `GET http://127.0.0.1:8093/web/health` |
| Web research | `POST /web/research` | `POST http://127.0.0.1:8093/web/research` |

Use the same File API auth as Search and `/llm/*`: local API token plus
Unix-socket desktop identity. Desktop clients should call File API, not
SearXNG, Crawl4AI, or port 8093.

## Do not

- Open SearXNG `:8888`, Crawl4AI, or this API from another machine
- Call these routes from Chat, Voice, or Files once File API facades exist
- Add a LAN port for web search
- Put the local API token in a URL
- Treat SearXNG HTML or Crawl4AI internals as the MarvinOS app contract
