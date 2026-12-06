#!/usr/bin/env bash
set -euo pipefail

mkdir -p /logs/verifier
cd /app

cp "/tests/test_group_help_sections.py" "/app/tests/test_group_help_sections.py"

echo "=== VERIFIER CLICK IMPORT CHECK ==="
python3 - <<'PY'
import click
print("IMPORTED_CLICK:", click.__file__)
assert click.__file__.startswith("/app/src/click/"), f"Unexpected click path: {click.__file__}"
PY

python3 - <<'PY' > /logs/verifier/selected-nodes.txt
import json
from pathlib import Path
f_ids = json.loads(Path("/tests/fail_to_pass.json").read_text(encoding="utf-8"))
p_ids = json.loads(Path("/tests/pass_to_pass.json").read_text(encoding="utf-8"))
for nid in [*f_ids, *p_ids]:
    print(nid)
PY
mapfile -t NODE_IDS < /logs/verifier/selected-nodes.txt
(( ${#NODE_IDS[@]} > 0 ))

set +e
python3 -m pytest -v -rA --junitxml=/logs/verifier/step3-combined.xml "${NODE_IDS[@]}" 2>&1 | tee /logs/verifier/pytest-output.log
pipeline_status=("${PIPESTATUS[@]}")
PYTEST_RC=${pipeline_status[0]}
(( pipeline_status[1] == 0 )) || exit 1
set -e

echo "PYTEST_EXIT_CODE=${PYTEST_RC}"
(( PYTEST_RC <= 1 )) || exit "$PYTEST_RC"
python3 /tests/score_results.py
