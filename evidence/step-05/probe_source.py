"""Independent Step 5 fixtures, run with python -B probe_source.py SOURCE."""
import dataclasses
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

audit = Path(__file__).resolve().parents[1]
source = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(source))
from factory import cli, families, harbor_runner
from factory.model_client import resolve_backend
from factory.repo_inspector import inspect_repository
from factory.scorer import compute_reward, parse_junit_outcomes

print(f"cwd={Path.cwd()} source={source} python={sys.executable}")
pin = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
backend = resolve_backend("local")
orig_batch = audit.parent / "runs" / "step03-batch-20261205-2210"
entry = json.loads((orig_batch / "batch-index.json").read_text())["tasks"][0]
package = orig_batch / entry["package"]
family = families.FAMILY_DEFINITIONS[0]
with tempfile.TemporaryDirectory(dir=audit) as scratch:
    tmp = Path(scratch)
    repo = tmp / "click"
    input_repo = audit.parent.parent / "click"
    subprocess.run(["git", "-c", f"safe.directory={input_repo.as_posix()}", "clone",
                    "--no-hardlinks", "--quiet", str(input_repo), str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "checkout", "--quiet", "--detach", pin], check=True)
    tip = subprocess.check_output(["git", "-c", f"safe.directory={input_repo.as_posix()}",
                                   "-C", str(input_repo), "rev-parse", "origin/main"], text=True).strip()
    subprocess.run(["git", "-C", str(repo), "update-ref", "refs/remotes/origin/main", tip], check=True)
    ctx = inspect_repository(repo, pin)
    # Use actual archived files in a *copy* and simulate a new runner failing.
    val_out = tmp / "validate"
    for agent in ("nop", "oracle"):
        trial = orig_batch / entry[agent]
        shutil.copytree(trial.parent.parent, val_out / agent / trial.parent.parent.name)
    failed_launch = subprocess.CompletedProcess([], 1, "", "simulated launch failure")
    with patch.object(harbor_runner.subprocess, "run", return_value=failed_launch):
        rc = cli.main(["validate", "--task", str(package), "--out", str(val_out),
                       "--harbor-bin", sys.executable])
    print("reused populated output + failed launch: validate exit", rc)

    no_grade = tmp / "ungraded"
    old_cwd = Path.cwd()
    try:
        os.chdir(tmp)
        rc = cli.main(["generate", "--repo", str(repo), "--base", pin, "--count", "1",
                       "--out", str(no_grade), "--provider", "local", "--no-run-harbor"])
    finally:
        os.chdir(old_cwd)
    manifest = json.loads((no_grade / "run_manifest.json").read_text())
    print("ungraded exit, accepted_count, task status:", rc, manifest["accepted_count"],
          manifest["tasks"][0]["attempt"]["status"])
    # Actual Git output with an upstream-only token, after >10 non-target hits.
    upstream_repo = tmp / "upstream"
    shutil.copytree(repo / "src" / "click", upstream_repo / "src" / "click")
    def git(*args):
        return subprocess.run(["git", "-C", str(upstream_repo), *args], check=True,
                              capture_output=True, text=True).stdout.strip()
    git("init", "-q")
    git("add", ".")
    git("-c", "user.name=Auditor", "-c", "user.email=audit@localhost",
        "commit", "-qm", "base")
    base = git("rev-parse", "HEAD")
    key = "step5_upstream_only"
    (upstream_repo / "CHANGES.md").write_text((key + "\n")*12)
    with (upstream_repo / "src/click/core.py").open("a") as out:
        out.write("\n# " + key + "\n")
    git("add", ".")
    git("-c", "user.name=Auditor", "-c", "user.email=audit@localhost",
        "commit", "-qm", "upstream-only keyword")
    tip = git("rev-parse", "HEAD")
    print("actual upstream target grep:", git("grep", "-n", "-F", key, tip,
                                              "--", "src/click/core.py"))
    git("checkout", "-q", "--detach", base)
    fixture_family = dataclasses.replace(family, novelty_keywords=[key])
    fixture_ctx = dataclasses.replace(ctx, repo_path=upstream_repo, upstream_head=tip)
    try:
        families.build_blueprint_for_family(fixture_family, fixture_ctx, backend)
        print("upstream target hit: ACCEPTED")
    except RuntimeError as exc:
        print("upstream target hit: REJECTED", exc)
    try:
        families.build_blueprint_for_family(family, dataclasses.replace(ctx, symbol_locations={}), backend)
    except RuntimeError as exc:
        print("missing AST anchor: REJECTED", exc)

    bad_xml = tmp / "extra.xml"
    bad_xml.write_text('<testsuite tests="3" errors="1"><testcase classname="tests.test_f" name="test_one"/>'
                       '<testcase classname="tests.test_r" name="test_two"/>'
                       '<testcase classname="tests.other" name="other"><error message="collection"/></testcase></testsuite>')
    f, r = ["tests/test_f.py::test_one"], ["tests/test_r.py::test_two"]
    outcomes, duplicates, errs = parse_junit_outcomes(bad_xml)
    result = compute_reward(f, r, outcomes, duplicates, errs)
    print("XML with unexpected collection error: valid, reward", result.valid, result.reward)

    # Run the emitted shell stages with a failing import and a pytest internal-error
    # code. Intercept invocations; the real shell still decides whether to score.
    from factory.packager import _render_test_sh
    sh = _render_test_sh("test_example.py").replace("/logs/verifier", "./logs/verifier").replace(
        "/tests/", "./tests/").replace("/app/tests/", "./app/tests/").replace("cd /app", "cd .")
    for kind in ("import", "pytest"):
        stage = tmp / kind
        (stage / "tests").mkdir(parents=True)
        (stage / "app/tests").mkdir(parents=True)
        (stage / "tests/test_example.py").write_text("")
        # The shell fixture's cp and python calls stand in for mounted container paths.
        lines = ["function cp { return 0; }", "function python3 {",
                 '  if [[ "$1" == "-" ]]; then',
                 '    input=$(cat); if [[ "$input" == *"import click"* ]]; then return '+
                 ("1" if kind == "import" else "0")+'; else echo test; return 0; fi',
                 '  fi', '  if [[ "$1" == "-m" ]]; then return '+("0" if kind == "import" else "3")+'; fi',
                 '  echo SCORE_CALLED; return 0;', "}"]
        (stage / "probe.sh").write_text("\n".join(lines)+"\n"+sh, newline="\n")
        proc = subprocess.run([r"C:/Program Files/Git/bin/bash.exe", "probe.sh"],
                              cwd=stage, text=True, capture_output=True)
        print(kind, "failure: shell rc", proc.returncode, "scorer called", "SCORE_CALLED" in proc.stdout)
