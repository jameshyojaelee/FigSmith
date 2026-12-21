#!/usr/bin/env bash
# Mirror the offline FigSmith Guide Book from docs/site/guide/ into
# apps/web/public/guide/ so GitHub Pages (/guide/) and Tauri Desktop always
# ship the identical zero-CDN, 100% offline handbook.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_DIR="${ROOT_DIR}/docs/site/guide"
DEST_DIR="${ROOT_DIR}/apps/web/public/guide"

if [[ ! -f "${SRC_DIR}/index.html" ]]; then
  echo "error: source guide not found at ${SRC_DIR}/index.html" >&2
  exit 1
fi

rm -rf "${DEST_DIR}"
mkdir -p "${DEST_DIR}"
cp -R "${SRC_DIR}/." "${DEST_DIR}/"

echo "Synced FigSmith Guide Book: ${SRC_DIR} -> ${DEST_DIR}"
