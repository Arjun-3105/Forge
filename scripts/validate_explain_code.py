#!/usr/bin/env python3
"""CI-style check: explain_code action gives concise, adaptive explanations."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions.explain_code import explain_code_snippet

# Short snippet — should produce a single-sentence explanation (≤200 chars)
SHORT_CODE = "x = [i**2 for i in range(10)]"

# Longer snippet — should include summary + bullet breakdown
LONG_CODE = """\
def merge_sort(arr):
    if len(arr) <= 1:
        return arr
    mid = len(arr) // 2
    left = merge_sort(arr[:mid])
    right = merge_sort(arr[mid:])
    result = []
    i = j = 0
    while i < len(left) and j < len(right):
        if left[i] < right[j]:
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1
    result.extend(left[i:])
    result.extend(right[j:])
    return result
"""


def main() -> int:
    failures = 0

    # Test 1: Short snippet → concise single sentence
    try:
        out = explain_code_snippet(SHORT_CODE)

        if not out or not out.strip():
            print("FAIL explain_code [short]: empty output")
            failures += 1
        elif "```" in out:
            print(f"FAIL explain_code [short]: contains markdown fences")
            failures += 1
        elif len(out) > 300:
            print(f"FAIL explain_code [short]: too verbose for short code ({len(out)} chars)")
            failures += 1
        else:
            print(f"OK  explain_code [short]: {out[:80]}")

    except Exception as exc:
        print(f"FAIL explain_code [short]: {exc}")
        failures += 1

    # Test 2: Long snippet → structured explanation with bullets
    try:
        out = explain_code_snippet(LONG_CODE)

        if not out or not out.strip():
            print("FAIL explain_code [long]: empty output")
            failures += 1
        elif "```" in out:
            print(f"FAIL explain_code [long]: contains markdown fences")
            failures += 1
        elif len(out) > 1000:
            print(f"FAIL explain_code [long]: too long ({len(out)} chars)")
            failures += 1
        else:
            # Should mention sort, merge, or recursion for merge sort
            keywords = ["sort", "merge", "recursiv", "divid", "array", "list"]
            if not any(kw in out.lower() for kw in keywords):
                print(f"FAIL explain_code [long]: missing domain keywords → {out[:80]}")
                failures += 1
            else:
                print(f"OK  explain_code [long]: {out[:80]}...")

    except Exception as exc:
        print(f"FAIL explain_code [long]: {exc}")
        failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
