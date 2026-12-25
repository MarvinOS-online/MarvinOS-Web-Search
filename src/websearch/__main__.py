"""Run the loopback web-search API."""

from __future__ import annotations

import uvicorn

from websearch.settings import load_settings


def main() -> None:
    settings = load_settings()
    uvicorn.run(
        "websearch.app:app",
        host=settings.bind,
        port=settings.port,
        log_level="info",
        access_log=True,
    )


if __name__ == "__main__":
    main()
