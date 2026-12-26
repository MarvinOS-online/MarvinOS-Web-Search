#!/usr/bin/env bash
# Build marvinos-web-search as a local .deb.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PKG_NAME="marvinos-web-search"
VERSION="${MARVINOS_WEB_SEARCH_VERSION:-$(date +%Y.%m.%d.%H%M)}"
ARCH="$(dpkg --print-architecture)"
OUT_DIR="${ROOT}/dist"
STAGE="$(mktemp -d "${TMPDIR:-/tmp}/${PKG_NAME}.XXXXXX")"
trap 'rm -rf "${STAGE}"' EXIT
chmod 0755 "${STAGE}"

# shellcheck disable=SC1091
source "${ROOT}/vendor/PINS"

"${ROOT}/scripts/fetch-vendor.sh"

WHEEL_DIR="${ROOT}/vendor/wheels"
BUILD_VENV="${ROOT}/.venv-build"
mkdir -p "${WHEEL_DIR}" "${OUT_DIR}"

if [[ ! -x "${BUILD_VENV}/bin/python" ]]; then
  python3 -m venv "${BUILD_VENV}"
fi
"${BUILD_VENV}/bin/pip" install -U pip setuptools wheel

echo "    downloading Python wheels"
"${BUILD_VENV}/bin/pip" download -d "${WHEEL_DIR}" \
  pip setuptools wheel pyyaml msgspec typing-extensions pybind11 granian
"${BUILD_VENV}/bin/pip" download -d "${WHEEL_DIR}" -r "${ROOT}/packaging/requirements-app.txt"
# SearXNG setup.py imports searx, which needs msgspec already present.
"${BUILD_VENV}/bin/pip" install pyyaml msgspec typing-extensions pybind11
"${BUILD_VENV}/bin/pip" wheel -w "${WHEEL_DIR}" --use-pep517 --no-build-isolation "${ROOT}/vendor/searxng"

echo "    stripping LiteLLM enterprise files from shipped wheels"
shopt -s nullglob
litellm_wheels=("${WHEEL_DIR}"/unclecode_litellm-*.whl)
shopt -u nullglob
if [[ "${#litellm_wheels[@]}" -eq 0 ]]; then
  echo "unclecode-litellm wheel is missing" >&2
  exit 1
fi
python3 "${ROOT}/scripts/strip-litellm-enterprise.py" "${litellm_wheels[@]}"

LIB_DIR="${STAGE}/usr/lib/${PKG_NAME}"
DEBIAN_DIR="${STAGE}/DEBIAN"
mkdir -p \
  "${LIB_DIR}/websearch" \
  "${LIB_DIR}/config" \
  "${LIB_DIR}/wheels" \
  "${STAGE}/usr/bin" \
  "${STAGE}/usr/sbin" \
  "${STAGE}/lib/systemd/system" \
  "${STAGE}/usr/share/doc/${PKG_NAME}" \
  "${DEBIAN_DIR}"

install -m 0644 \
  "${ROOT}/src/websearch/__init__.py" \
  "${ROOT}/src/websearch/__main__.py" \
  "${ROOT}/src/websearch/app.py" \
  "${ROOT}/src/websearch/auth.py" \
  "${ROOT}/src/websearch/crawl.py" \
  "${ROOT}/src/websearch/searx.py" \
  "${ROOT}/src/websearch/settings.py" \
  "${ROOT}/src/websearch/sources.py" \
  "${ROOT}/src/websearch/vision.py" \
  "${LIB_DIR}/websearch/"
install -m 0644 "${ROOT}/config/searxng-settings.yml" "${LIB_DIR}/config/searxng-settings.yml"
install -m 0644 "${ROOT}/config/web-search.env" "${LIB_DIR}/config/web-search.env"
install -m 0644 "${ROOT}/config/sources.json" "${LIB_DIR}/config/sources.json"
install -m 0644 "${ROOT}/packaging/requirements-app.txt" "${LIB_DIR}/requirements-app.txt"
install -m 0755 "${ROOT}/src/bin/marvinos-web-search" "${STAGE}/usr/bin/marvinos-web-search"
install -m 0755 "${ROOT}/src/sbin/marvinos-web-search-setup" "${STAGE}/usr/sbin/marvinos-web-search-setup"
install -m 0644 "${ROOT}/src/systemd/marvinos-searxng.service" "${STAGE}/lib/systemd/system/"
install -m 0644 "${ROOT}/src/systemd/marvinos-web-search.service" "${STAGE}/lib/systemd/system/"
install -m 0644 "${ROOT}/src/systemd/marvinos-web-search.target" "${STAGE}/lib/systemd/system/"
install -m 0644 "${ROOT}/packaging/copyright" "${STAGE}/usr/share/doc/${PKG_NAME}/copyright"
install -m 0644 "${ROOT}/LICENSE" "${STAGE}/usr/share/doc/${PKG_NAME}/AGPLv3.txt"
install -m 0644 "${ROOT}/AS-IS.txt" "${STAGE}/usr/share/doc/${PKG_NAME}/AS-IS.txt"
install -m 0644 "${ROOT}/NOTICE" "${STAGE}/usr/share/doc/${PKG_NAME}/NOTICE"
install -m 0644 "${ROOT}/README.md" "${STAGE}/usr/share/doc/${PKG_NAME}/README.md"
install -m 0644 "${ROOT}/docs/api.md" "${STAGE}/usr/share/doc/${PKG_NAME}/api.md"
install -m 0644 "${ROOT}/vendor/PINS" "${STAGE}/usr/share/doc/${PKG_NAME}/PINS"

# Ship SearXNG source for the local venv install and AGPL corresponding source.
mkdir -p "${LIB_DIR}/searxng"
tar -C "${ROOT}/vendor/searxng" --exclude .git -cf - . | tar -C "${LIB_DIR}/searxng" -xf -
cp -a "${WHEEL_DIR}/." "${LIB_DIR}/wheels/"

if [[ -f "${ROOT}/vendor/searxng/LICENSE" ]]; then
  install -m 0644 "${ROOT}/vendor/searxng/LICENSE" \
    "${STAGE}/usr/share/doc/${PKG_NAME}/SearXNG-LICENSE"
fi

INSTALLED_SIZE="$(du -sk "${STAGE}/usr" | awk '{print $1}')"
cat > "${DEBIAN_DIR}/control" <<EOF
Package: ${PKG_NAME}
Version: ${VERSION}
Section: web
Priority: optional
Architecture: ${ARCH}
Maintainer: MarvinOS <https://github.com/MarvinOS-online>
Homepage: https://github.com/MarvinOS-online/MarvinOS-Web-Search
Installed-Size: ${INSTALLED_SIZE}
Depends: marvinos-desktop, chromium, python3 (>= 3.11), python3-venv, python3-pip, openssl, ca-certificates, adduser, curl
Description: MarvinOS host-local web search for LLM research
 SearXNG finds websites. Crawl4AI extracts cleaned page content.
 Debian Chromium renders each page. File API vision can read a
 full-page screenshot for human-visible text.
 The local API returns search hits plus markdown and visible text for an LLM.
 Services bind to loopback only.
EOF

cat > "${DEBIAN_DIR}/postinst" <<'EOF'
#!/bin/sh
set -e
if [ -x /usr/sbin/marvinos-web-search-setup ]; then
  /usr/sbin/marvinos-web-search-setup
fi
if command -v systemctl >/dev/null 2>&1; then
  systemctl daemon-reload >/dev/null 2>&1 || true
  systemctl enable marvinos-searxng.service >/dev/null 2>&1 || true
  systemctl enable marvinos-web-search.service >/dev/null 2>&1 || true
  systemctl enable marvinos-web-search.target >/dev/null 2>&1 || true
  if [ -d /run/systemd/system ]; then
    systemctl restart marvinos-searxng.service >/dev/null 2>&1 || true
    systemctl restart marvinos-web-search.service >/dev/null 2>&1 || true
    systemctl start marvinos-web-search.target >/dev/null 2>&1 || true
    i=0
    while [ "$i" -lt 30 ]; do
      if curl -fsS --max-time 2 http://127.0.0.1:8093/web/health >/dev/null 2>&1; then
        break
      fi
      i=$((i + 1))
      sleep 1
    done
  fi
fi
exit 0
EOF
chmod 0755 "${DEBIAN_DIR}/postinst"

cat > "${DEBIAN_DIR}/prerm" <<'EOF'
#!/bin/sh
set -e
if command -v systemctl >/dev/null 2>&1; then
  systemctl disable --now marvinos-web-search.target >/dev/null 2>&1 || true
  systemctl disable --now marvinos-web-search.service >/dev/null 2>&1 || true
  systemctl disable --now marvinos-searxng.service >/dev/null 2>&1 || true
fi
exit 0
EOF
chmod 0755 "${DEBIAN_DIR}/prerm"

find "${STAGE}" -type d -exec chmod 0755 {} \;
DEB="${OUT_DIR}/${PKG_NAME}_${VERSION}_${ARCH}.deb"
dpkg-deb --root-owner-group --build "${STAGE}" "${DEB}"
echo "built ${DEB}"
echo "pinned SearXNG ${SEARXNG_COMMIT} Crawl4AI ${CRAWL4AI_VERSION}"
