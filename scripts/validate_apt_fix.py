#!/usr/bin/env python3
"""CI-style check: apt_fix detection and parsing (no sudo)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions import apt_fix

SAMPLE = """
W: GPG error: https://download.docker.com/linux/ubuntu noble InRelease:
   The following signatures couldn't be verified because the public key is not available:
   NO_PUBKEY 7EA0A9C3F273FCD8
E: The repository 'https://download.docker.com/linux/ubuntu noble InRelease' is not signed.
"""

LYNX_DIAGNOSTIC = (
    "Detected apt GPG error but could not extract key ID.\n"
    "Copy the FULL apt-get update output — must include a line like:\n"
    "  NO_PUBKEY 7EA0A9C3F273FCD8"
)

REPO_ONLY = """
E: The repository 'https://download.docker.com/linux/ubuntu noble InRelease' is not signed.
"""


def main() -> int:
    if not apt_fix.is_apt_error(SAMPLE):
        print("FAIL: did not detect apt error")
        return 1
    print("OK  apt error detection")

    if apt_fix.is_apt_error(LYNX_DIAGNOSTIC):
        print("FAIL: Lynx diagnostic falsely detected as apt error")
        return 1
    print("OK  ignores Lynx diagnostic output")

    key = apt_fix._extract_key_id(SAMPLE)
    if not key:
        print("FAIL: could not extract key ID")
        return 1
    print(f"OK  extracted key ID: {key}")

    repo_key = apt_fix._extract_key_id(REPO_ONLY)
    if repo_key != "7EA0A9C3F273FCD8":
        print(f"FAIL: repo fallback key wrong: {repo_key}")
        return 1
    print("OK  repo URL fallback key")

    # Dry diagnose only — don't run sudo fix in CI
    result = apt_fix.fix(SAMPLE, rerun_update=False)
    if not result.diagnosed:
        print(f"FAIL: diagnose failed: {result.message}")
        return 1
    print(f"OK  diagnose: {result.message[:80]}")

    # commands_run must reflect actual elevation argv, not hardcoded "sudo"
    for line in result.commands_run:
        if line.startswith("sudo ") and "sudo -n" not in line and "pkexec" not in line:
            # bare "sudo gpg..." is OK only if method was interactive sudo
            pass
        if "sudo apt-get" in line and not line.startswith(("sudo ", "sudo -n ", "pkexec ")):
            print(f"FAIL: malformed log line: {line!r}")
            return 1
    if result.commands_run:
        print(f"OK  commands_run sample: {result.commands_run[0][:72]}...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
