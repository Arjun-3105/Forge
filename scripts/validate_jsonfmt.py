#!/usr/bin/env python3
"""CI-style check: jsonfmt action produces valid formatted JSON."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions.jsonfmt import format_and_fix_json

# 1. Already-valid minified JSON
MINIFIED = '{"name":"Alice","age":30,"scores":[95,87,100],"active":true}'

# 2. Python dict (single quotes, no-JSON syntax)
PYTHON_DICT = "{'name': 'Bob', 'tags': ['dev', 'ops'], 'count': 42}"

# 3. Broken JSON (trailing comma, missing closing brace)
BROKEN = '{"host": "localhost", "port": 5432, "db": "myapp",}'


def _is_valid_json(s: str) -> bool:
    try:
        json.loads(s)
        return True
    except Exception:
        return False


def _is_indented(s: str) -> bool:
    """Check that output has at least 2-space indentation."""
    return "  " in s or "\t" in s


def main() -> int:
    failures = 0

    cases = [
        ("minified", MINIFIED),
        ("python-dict", PYTHON_DICT),
        ("broken-json", BROKEN),
    ]

    for label, sample in cases:
        try:
            result = format_and_fix_json(sample)

            if not _is_valid_json(result):
                print(f"FAIL jsonfmt [{label}]: output is not valid JSON → {result[:80]}")
                failures += 1
            elif not _is_indented(result):
                print(f"FAIL jsonfmt [{label}]: output not indented → {result[:80]}")
                failures += 1
            elif "```" in result:
                print(f"FAIL jsonfmt [{label}]: contains markdown fences")
                failures += 1
            else:
                print(f"OK  jsonfmt [{label}]: valid JSON, {len(result)} chars")

        except Exception as exc:
            print(f"FAIL jsonfmt [{label}]: {exc}")
            failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
