# Notes for coding agents (MarvinOS Web Search)

MarvinOS Web Search is a separate host-local service. SearXNG finds websites.
Crawl4AI extracts cleaned page content. The local API returns both so an LLM
can read the web. Do **not** add a desktop UI. Do **not** add a LAN port.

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
- Thin clients run this package locally. Web search needs the internet, not a GPU.

## API

Canonical contract: [`docs/api.md`](docs/api.md). Keep that file in sync with
`src/websearch/app.py`.

- `GET /web/health` — loopback, no token
- `POST /web/research` — `{query, max_pages}`, local API token required

Apps should later call File API `/web/*` facades, the same way Voice calls
`/llm/*` and `/whisper/*`. Until AIFS ships those facades, local callers use
the loopback API and the MarvinOS local API token.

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
