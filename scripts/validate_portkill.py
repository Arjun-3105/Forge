#!/usr/bin/env python3
"""CI-style check: portkill action parses port numbers and handles not-found gracefully."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions.portkill import find_and_kill_port

CASES = [
    # (input_text, must_contain_port, expect_error)
    ("Port 9999 is already in use", "9999", False),
    ("Error: EADDRINUSE :3001", "3001", False),
    ("Address already in use on port 7777", "7777", False),
    ("connection refused", None, True),   # no port number — should raise ValueError
]


def main() -> int:
    failures = 0

    for text, port, expect_error in CASES:
        try:
            result = find_and_kill_port(text)

            if expect_error:
                print(f"FAIL portkill [{text[:30]!r}]: expected ValueError but got: {result[:60]}")
                failures += 1
                continue

            if port and port not in result:
                print(f"FAIL portkill [{text[:30]!r}]: port {port} not in output → {result[:80]}")
                failures += 1
            elif "```" in result:
                print(f"FAIL portkill [{text[:30]!r}]: contains markdown fences")
                failures += 1
            else:
                print(f"OK  portkill [{text[:30]!r}]: {result[:70]}")

        except ValueError as exc:
            if expect_error:
                print(f"OK  portkill [no-port]: correctly raised ValueError: {exc}")
            else:
                print(f"FAIL portkill [{text[:30]!r}]: unexpected ValueError: {exc}")
                failures += 1
        except Exception as exc:
            print(f"FAIL portkill [{text[:30]!r}]: {exc}")
            failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
