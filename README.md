# MarvinOS Web Search

Host-local web research for MarvinOS. This repository builds the
`marvinos-web-search` Debian package.

- **SearXNG** finds websites and returns search hits.
- **Crawl4AI** visits those pages and extracts cleaned markdown.
- The local API combines both into one research result an LLM can read.

There is no desktop UI. Services bind to loopback only.

## Build

```bash
./build.sh
```

The package lands in `dist/marvinos-web-search_<version>_amd64.deb`.

## Install

```bash
sudo apt install ./dist/marvinos-web-search_*_amd64.deb
```

## Use

```bash
marvinos-web-search health
marvinos-web-search research "debian trixie searxng" 2
```

API details: [`docs/api.md`](docs/api.md).

- `GET http://127.0.0.1:8093/web/health`
- `POST http://127.0.0.1:8093/web/research`

Runtime web search needs outbound internet. The package itself can install from
the shipped wheels and Playwright Chromium.

## Other MarvinOS repos

- Product map: [MarvinOS-online/MarvinOS](https://github.com/MarvinOS-online/MarvinOS)
- Apps and setup: [MarvinOS-online/MarvinOS-AIFS](https://github.com/MarvinOS-online/MarvinOS-AIFS)
- Installer ISO: [MarvinOS-online/MarvinOS-ISO](https://github.com/MarvinOS-online/MarvinOS-ISO)
- Host firewall: [MarvinOS-online/MarvinOS-Firewall](https://github.com/MarvinOS-online/MarvinOS-Firewall)
- Voice: [MarvinOS-online/MarvinOS-Voice](https://github.com/MarvinOS-online/MarvinOS-Voice)
