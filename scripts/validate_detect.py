#!/usr/bin/env python3
"""CI-style check: clipboard auto-detection."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from detect import detect, is_high_confidence

SAMPLES = {
    "aptfix": "NO_PUBKEY 7EA0A9C3F273FCD8\nGPG error: https://download.docker.com",
    "error": "Traceback (most recent call last):\n  File \"x.py\"\nModuleNotFoundError: No module named 'foo'",
    "diffrisk": "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-PermitRootLogin no\n+PermitRootLogin yes",
    "csv": "Name    Age\nAlice   30\nBob     25",
}


def main() -> int:
    failures = 0
    for expected, text in SAMPLES.items():
        d = detect(text)
        if d is None:
            print(f"FAIL {expected}: no detection")
            failures += 1
        elif d.keyword != expected:
            print(f"FAIL {expected}: got {d.keyword} ({d.confidence:.0%})")
            failures += 1
        else:
            hi = "quick-run" if is_high_confidence(d) else "palette"
            print(f"OK  {expected}: {d.confidence:.0%} → {hi}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
