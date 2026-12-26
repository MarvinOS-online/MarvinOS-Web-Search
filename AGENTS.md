# Notes for coding agents (MarvinOS Web Search)

MarvinOS Web Search is a separate host-local service. SearXNG finds websites.
Crawl4AI renders each page in Chromium and extracts cleaned markdown plus
the text a person can see. File API vision can still read a full-page
screenshot when `MARVINOS_WEB_SEARCH_VISION=1`. The local API returns both
so an LLM can read the web. Do **not** add a desktop UI. Do **not** add a
LAN port.

This tree ships `marvinos-web-search`. ISO pins and stages that `.deb` later.
Do not rebuild the ISO from this repo.

Work on branch **`nextgen`** unless the owner asks otherwise.

## Cross-repo rule

When another MarvinOS repo must change, append a dated note to that repo's
working-tree `AGENTS.md` and tell the owner that agent has to make the change.
Do not edit AIFS, ISO, Firewall, Voice, or umbrella sources from this tree.

## Runtime

- Native Python venvs and systemd. No Docker.
- SearXNG: `127.0.0.1:8888`
- Orchestrator API: `127.0.0.1:8093`
- Thin clients run this package locally. Web search needs the internet.
  Optional vision uses File API `/llm/vision` on `/run/marvinos/file-api.sock`.
- Prefer `pages[].visible_text` for facts a person can see. `pages[].markdown`
  can still contain hidden DOM text.
- Default `visible_text` comes from the rendered Chromium page after hidden
  nodes are removed. Vision stays off unless `MARVINOS_WEB_SEARCH_VISION=1`.
- Selected research pages are crawled in parallel. Result order still matches
  the ranked hit order.
- Full-page scrolling waits 0.05 seconds between steps. Crawl4AI’s default
  is 0.2 seconds.
- Chromium `alt` attributes are stripped before extraction so broken images
  do not paint hidden alt text into the result.
- Search stays on the open web. A curated catalog prefers and labels
  stronger publishers. Community sources such as Reddit remain available as
  experience or opinion, not as confirmed facts.
- Catalog: `/etc/marvinos/web-search/sources.json`. Ranking is on by default.
- Page rendering uses Debian Chromium through Playwright. Do not ship Chrome
  for Testing, Widevine, or Playwright's FFmpeg build.

## Licensing — AGPLv3 + AS-IS

**MarvinOS-authored** software in this tree is licensed under the **GNU Affero
General Public License v3 (AGPLv3)**. Selling support is allowed; commercial
use without a support contract is allowed.

The package is a multi-license aggregate: SearXNG (AGPL-3.0-or-later),
Crawl4AI (Apache-2.0 plus attribution), Debian Chromium, and Python wheels
keep their own licenses. Do **not** describe the whole package as AGPL-only.

Required legal texts: `LICENSE`, `AS-IS.txt`, and `NOTICE`.

## API

Canonical contract: [`docs/api.md`](docs/api.md). Keep that file in sync with
`src/websearch/app.py`.

- `GET /web/health` — loopback, no token
- `POST /web/research` — `{query, max_pages}`, local API token required

Apps should call File API `/web/*` facades, the same way Voice calls
`/llm/*` and `/whisper/*`. Local callers may also use the loopback API and
the MarvinOS local API token.

## Build

```bash
./build.sh
```

The package lands in `dist/marvinos-web-search_<version>_amd64.deb` (`dist/` is
gitignored). Pins live in `vendor/PINS`.

## Install on a development host

```bash
sudo apt install ./dist/marvinos-web-search_*_amd64.deb
```

## Out of scope

- Chat / Ask UI
- File API facade implementation (AIFS)
- ISO staging, unless the owner asks
- New LAN ports or bind-address changes
