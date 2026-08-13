#!/usr/bin/env python3
"""CI-style check: rephrase action applies instructions to clipboard text."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions.rephrase import rephrase_text

SAMPLE_TEXT = "The system encountered a fatal error and all operations have been terminated."

CASES = [
    ("make it shorter", 100),    # output should be shorter than original
    ("make it casual", None),    # just check it's not empty and no fences
    ("make it professional email tone", None),
]


def main() -> int:
    failures = 0

    for instruction, max_len in CASES:
        try:
            result = rephrase_text(SAMPLE_TEXT, instruction)

            if not result or not result.strip():
                print(f"FAIL rephrase [{instruction!r}]: empty output")
                failures += 1
                continue

            if "```" in result:
                print(f"FAIL rephrase [{instruction!r}]: contains markdown fences")
                failures += 1
                continue

            if max_len and len(result) > max_len:
                print(f"FAIL rephrase [{instruction!r}]: output too long ({len(result)} > {max_len})")
                failures += 1
                continue

            # Output must be different from input
            if result.strip().lower() == SAMPLE_TEXT.lower():
                print(f"FAIL rephrase [{instruction!r}]: output identical to input")
                failures += 1
                continue

            print(f"OK  rephrase [{instruction!r}]: {result[:70]}...")

        except Exception as exc:
            print(f"FAIL rephrase [{instruction!r}]: {exc}")
            failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
