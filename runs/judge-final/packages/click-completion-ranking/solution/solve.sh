#!/usr/bin/env bash
set -euo pipefail

cd /app
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PATCH_FILE="${SCRIPT_DIR}/feature.patch"

if [ ! -f "${PATCH_FILE}" ]; then
  echo "Missing patch file: ${PATCH_FILE}" >&2
  exit 1
fi

git apply --check "${PATCH_FILE}"
git apply "${PATCH_FILE}"
git status --short

python3 - <<'PY'
import click
print("IMPORTED_CLICK:", click.__file__)
assert click.__file__.startswith("/app/src/click/"), f"Unexpected click path: {click.__file__}"
PY
