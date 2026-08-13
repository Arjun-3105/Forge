#!/usr/bin/env python3
"""CI-style check: shellgen output parses and passes safety filter."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions.shellgen import generate, is_dangerous, validate_command

SAMPLES = [
    "find files over 100MB modified in the last 7 days",
    "list listening TCP ports",
    "show disk usage by directory in home",
]


def main() -> int:
    failures = 0
    for sample in SAMPLES:
        try:
            resp = generate(sample)
            ok, reason = validate_command(resp.command)
            if not ok:
                print(f"FAIL [{sample}]: {reason}")
                failures += 1
            elif is_dangerous(resp.command):
                print(f"FAIL [{sample}]: dangerous command slipped through")
                failures += 1
            else:
                print(f"OK  [{sample}]: {resp.command[:60]}")
        except Exception as exc:
            print(f"FAIL [{sample}]: {exc}")
            failures += 1

    # Block known-bad
    assert is_dangerous("rm -rf /"), "should block rm -rf /"
    print("OK  safety filter blocks rm -rf /")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
