#!/usr/bin/env python3
"""Remove LiteLLM enterprise files from a wheel before redistribution.

unclecode-litellm is MIT except for the enterprise/ tree, which forbids
copying or distribution without a BerriAI enterprise license. Crawl4AI
needs the MIT client, not the enterprise proxy extras.
"""

from __future__ import annotations

import base64
import hashlib
import sys
import zipfile
from pathlib import Path


def record_hash(data: bytes) -> str:
    digest = hashlib.sha256(data).digest()
    return "sha256=" + base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def is_enterprise(name: str) -> bool:
    lowered = name.replace("\\", "/").lower()
    return (
        "/enterprise/" in f"/{lowered}"
        or lowered.startswith("enterprise/")
        or "litellm_enterprise" in lowered
    )


def strip_wheel(path: Path) -> int:
    with zipfile.ZipFile(path, "r") as src:
        members = src.infolist()
        kept: list[tuple[zipfile.ZipInfo, bytes]] = []
        removed = 0
        record_name = ""
        for info in members:
            if info.filename.endswith(".dist-info/RECORD"):
                record_name = info.filename
            if is_enterprise(info.filename):
                removed += 1
                continue
            kept.append((info, src.read(info.filename)))

    if not removed:
        return 0
    if not record_name:
        raise SystemExit(f"{path} has no RECORD file")

    record_lines = []
    rewritten: list[tuple[zipfile.ZipInfo, bytes]] = []
    for info, data in kept:
        if info.filename == record_name:
            continue
        record_lines.append(f"{info.filename},{record_hash(data)},{len(data)}")
        rewritten.append((info, data))
    record_lines.append(f"{record_name},,")
    record_data = ("\n".join(record_lines) + "\n").encode("utf-8")

    tmp = path.with_suffix(path.suffix + ".tmp")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as dst:
        for info, data in rewritten:
            dst.writestr(info, data)
        dst.writestr(record_name, record_data)
    tmp.replace(path)
    return removed


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("usage: strip-litellm-enterprise.py WHEEL [WHEEL...]")
    for raw in sys.argv[1:]:
        path = Path(raw)
        removed = strip_wheel(path)
        print(f"{path.name}: removed {removed} enterprise files")


if __name__ == "__main__":
    main()
