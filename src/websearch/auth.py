"""Local API token check for research calls."""

from __future__ import annotations

import hmac
from pathlib import Path

from fastapi import Header, HTTPException, Request


def read_token(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def extract_presented_token(
    x_marvinos_token: str | None,
    authorization: str | None,
) -> str:
    if x_marvinos_token:
        return x_marvinos_token.strip()
    if authorization:
        scheme, _, remainder = authorization.partition(" ")
        if scheme.lower() == "bearer":
            return remainder.strip()
    return ""


def require_local_token(
    request: Request,
    token_file: Path,
    x_marvinos_token: str | None = Header(default=None, alias="x-marvinos-token"),
    authorization: str | None = Header(default=None),
) -> None:
    expected = read_token(token_file)
    if not expected:
        # Token is provisioned by marvinos-desktop. Until it exists, keep the
        # API on loopback and allow local callers.
        client = request.client.host if request.client else ""
        if client in {"127.0.0.1", "::1", "localhost"}:
            return
        raise HTTPException(status_code=401, detail="local API token is missing")
    presented = extract_presented_token(x_marvinos_token, authorization)
    if not presented or not hmac.compare_digest(presented, expected):
        raise HTTPException(status_code=401, detail="missing or invalid local API token")
