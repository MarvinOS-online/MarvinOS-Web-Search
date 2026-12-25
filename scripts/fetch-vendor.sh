#!/usr/bin/env bash
# Fetch the pinned SearXNG tree into vendor/searxng.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "${ROOT}/vendor/PINS"

DEST="${ROOT}/vendor/searxng"
if [[ -d "${DEST}/.git" ]]; then
  current="$(git -C "${DEST}" rev-parse HEAD)"
  if [[ "${current}" == "${SEARXNG_COMMIT}" ]]; then
    echo "SearXNG already at ${SEARXNG_COMMIT}"
    exit 0
  fi
fi

rm -rf "${DEST}"
git clone --filter=blob:none "${SEARXNG_GIT_URL}" "${DEST}"
git -C "${DEST}" checkout --detach "${SEARXNG_COMMIT}"
echo "SearXNG pinned at $(git -C "${DEST}" rev-parse HEAD)"
