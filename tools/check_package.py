"""Inspect the static Linux Harbor package for the Innodata Click pilot."""

import argparse
import json
import sys
from pathlib import Path

BASE = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


def inspect(folder: Path) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from factory.harbor_runner import check_static_package

    return check_static_package(folder, expected_base_sha=BASE)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.task), indent=2))
    except (OSError, ValueError) as exc:
        sys.exit(f"Package check: {exc}")
