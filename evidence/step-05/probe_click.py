"""Run a weakened reference and public feature tests against the recorded upstream."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

audit = Path(__file__).resolve().parents[1]
base = audit / "click"
packages = audit / "project/runs/step03-batch-20261205-2210/packages"
mode = sys.argv[1]
scratch = Path(tempfile.mkdtemp(prefix="probe-" + mode + "-", dir=audit))
revision = {"mutation": "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
            "upstream": "08b803cf32ceb2ae6a772c62d5da42757a897d44"}[mode]
archive = scratch / "source.zip"
subprocess.run(["git", "-C", str(base), "archive", "--format=zip", "-o", str(archive), revision], check=True)
with zipfile.ZipFile(archive) as z:
    z.extractall(scratch)
env = {**os.environ, "PYTHONPATH": str(scratch / "src")}
def run(args):
    return subprocess.run(args, cwd=scratch, env=env, check=False).returncode

features = []
for pkg in sorted(packages.iterdir()):
    if mode == "mutation" and "prompt-retry" not in pkg.name:
        continue
    for test in (pkg / "tests").glob("test_*.py"):
        shutil.copy(test, scratch / "tests")
    features.extend(json.loads((pkg / "tests/fail_to_pass.json").read_text()))
    if mode == "mutation":
        assert run(["git", "init", "--quiet"]) == 0
        assert run(["git", "apply", "--ignore-space-change", str(pkg / "solution/feature.patch")]) == 0
        fn = scratch / "src/click/termui.py"
        content = fn.read_text()
        before, unique, after = content.rpartition("        attempts += 1")
        assert unique and before.count("attempts += 1") == 1
        fn.write_text(before + "        # deliberately omit confirmation attempt" + after)
        features.extend(json.loads((pkg / "tests/pass_to_pass.json").read_text()))
xml = audit / "logs" / (mode + ".xml")
print("Revision", revision, "selectors", len(features), flush=True)
assert run([sys.executable, "-c", "from pathlib import Path; import click; print(click.__file__); assert Path(click.__file__).resolve().is_relative_to(Path.cwd())"]) == 0
rc = run([sys.executable, "-m", "pytest", "-q", "--tb=short", "--junitxml=" + str(xml), *features])
import xml.etree.ElementTree as ET
cases = list(ET.parse(xml).iter("testcase"))
failed = [c.get("name") for c in cases if c.find("failure") is not None]
assert rc == 1 and len(cases) == len(features)
assert all(c.find("error") is None and c.find("skipped") is None for c in cases)
if mode == "mutation":
    assert failed == ["test_prompt_max_attempts_applies_to_confirmation_mismatch"]
else:
    assert len(failed) == len(features)
print("Expected failures observed:", len(failed))

