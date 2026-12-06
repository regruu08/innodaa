"""Log one local audit command, retaining its exit status and elapsed time."""
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time

audit = Path(__file__).resolve().parent
label, directory, *command = sys.argv[1:]
cwd = (audit / directory).resolve()
if label != Path(label).name or not command:
    raise SystemExit("Expected a log name, working directory and command")
logdir = audit / "logs"
logdir.mkdir(exist_ok=True)
env = os.environ.copy()
env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", PIP_DISABLE_PIP_VERSION_CHECK="1")
for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY"):
    env.pop(name, None)
start = time.monotonic()
record = dict(command=command, cwd=str(cwd), started=datetime.datetime.now().astimezone().isoformat())
with (logdir / (label + ".log")).open("xb") as stream:
    p = subprocess.run(command, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT)
record.update(exit=p.returncode, seconds=round(time.monotonic()-start, 3))
(logdir / (label + ".json")).write_text(json.dumps(record, indent=2), encoding="utf-8")
print(label, p.returncode, record["seconds"])
sys.exit(p.returncode)
