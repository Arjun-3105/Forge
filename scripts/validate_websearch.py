#!/usr/bin/env python3
"""CI-style check: websearch action returns a non-empty, concise answer."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions.websearch import search_ddg

CASES = [
    ("what is the capital of France", ["Paris"]),
    ("python list comprehension syntax", ["list", "for", "in", "["]),
]


def main() -> int:
    failures = 0

    for query, expected_keywords in CASES:
        try:
            result = search_ddg(query)

            if not result or not result.strip():
                print(f"FAIL websearch [{query!r}]: empty output")
                failures += 1
                continue

            if "```" in result:
                print(f"FAIL websearch [{query!r}]: contains markdown fences")
                failures += 1
                continue

            if len(result) > 600:
                print(f"FAIL websearch [{query!r}]: too long ({len(result)} chars, max 600)")
                failures += 1
                continue

            # At least one expected keyword must appear
            found = [kw for kw in expected_keywords if kw.lower() in result.lower()]
            if not found:
                print(f"FAIL websearch [{query!r}]: no expected keywords {expected_keywords} in: {result[:80]}")
                failures += 1
            else:
                print(f"OK  websearch [{query!r}]: {result[:70]}...")

        except Exception as exc:
            print(f"FAIL websearch [{query!r}]: {exc}")
            failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
