#!/usr/bin/env python3
"""CI-style check: inject copy/paste pipeline (wl-copy at minimum)."""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from inject import copy_text


def main() -> int:
    test_text = "lynx-inject-test-12345"
    if not copy_text(test_text):
        print("FAIL: wl-copy unavailable or failed")
        return 1

    try:
        proc = subprocess.run(
            ["wl-paste", "--no-newline"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.stdout != test_text:
            print(f"FAIL: clipboard mismatch: {proc.stdout!r}")
            return 1
    except FileNotFoundError:
        print("SKIP: wl-paste not available in this environment")
        return 0

    # ydotool requires uinput — just check binary exists
    try:
        subprocess.run(["ydotool", "--help"], capture_output=True, timeout=5)
        print("OK  ydotool present")
    except FileNotFoundError:
        print("WARN ydotool not installed (paste injection won't work)")

    print("OK  wl-copy round-trip")
    return 0


if __name__ == "__main__":
    sys.exit(main())
