#!/usr/bin/env bash
# Build the MarvinOS web-search Debian package into dist/.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "${ROOT}/packaging/marvinos-web-search/build-deb.sh" "$@"
