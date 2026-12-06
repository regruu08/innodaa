"""Print a Markdown table for a Step 3 index after the project's batch audit succeeds."""

import argparse
import json
import os
import runpy
from pathlib import Path
from urllib.parse import quote


def relative_link(label, path, doc):
    relative = Path(os.path.relpath(path, doc.parent)).as_posix()
    return f"[{label}]({quote(relative, safe='/.-_')})"


def render(index, doc, checker):
    audit = runpy.run_path(str(checker))["audit"]
    counts = audit(index)
    rows = json.loads(index.read_text(encoding="utf-8-sig"))["tasks"]
    lines = [
        "| Task | Nop features | Nop regressions | Oracle features | Oracle regressions | Nop reward | Oracle reward |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row, (name, nf, nr) in zip(rows, counts, strict=True):
        pkg = (index.parent / row["package"] / "instruction.md").resolve(strict=True)
        roles = [(index.parent / row[r]).resolve(strict=True) for r in ("nop", "oracle")]
        rewards = [
            json.loads(p.read_text(encoding="utf-8-sig"))["verifier_result"]["rewards"]["reward"]
            for p in roles
        ]
        links = [relative_link(f"{v:.1f}", p, doc) for v, p in zip(rewards, roles, strict=True)]
        lines.append(
            f"| {relative_link(name, pkg, doc)} | 0/{nf} | {nr}/{nr} | {nf}/{nf} | {nr}/{nr} | {links[0]} | {links[1]} |"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--index", type=Path, required=True)
    p.add_argument(
        "--doc",
        type=Path,
        required=True,
        help="Eventual Markdown file; used only for relative links",
    )
    p.add_argument(
        "--checker",
        type=Path,
        default=Path(".agents/skills/innodata-harbor-batch/scripts/check_batch.py"),
    )
    a = p.parse_args()
    print(render(a.index.resolve(strict=True), a.doc.resolve(), a.checker.resolve(strict=True)))
