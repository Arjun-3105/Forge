#!/usr/bin/env python3
"""CI-style check: transform outputs are valid CSV / 3 flashcards."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions.transform import (
    to_csv,
    to_flashcards,
    validate_csv_output,
    validate_flashcards_output,
)

SAMPLE_MESSY = """
Name    Age    City
Alice   30     NYC
Bob     25     LA
Charlie 35     Chicago
"""

SAMPLE_NOTES = """
Photosynthesis converts light energy into chemical energy in chloroplasts.
The light-dependent reactions occur in the thylakoid membranes.
The Calvin cycle fixes CO2 into glucose in the stroma.
ATP and NADPH are produced during the light reactions.
"""


def main() -> int:
    failures = 0

    try:
        csv_out = to_csv(SAMPLE_MESSY)
        if not validate_csv_output(csv_out):
            print(f"FAIL csv: invalid output:\n{csv_out[:200]}")
            failures += 1
        else:
            print(f"OK  csv: {csv_out.splitlines()[0]}")
    except Exception as exc:
        print(f"FAIL csv: {exc}")
        failures += 1

    try:
        fc_out = to_flashcards(SAMPLE_NOTES)
        if not validate_flashcards_output(fc_out):
            print(f"FAIL flashcards: expected 3 Q/A pairs:\n{fc_out[:200]}")
            failures += 1
        else:
            print(f"OK  flashcards: 3 pairs generated")
    except Exception as exc:
        print(f"FAIL flashcards: {exc}")
        failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
