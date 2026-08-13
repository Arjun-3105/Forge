#!/usr/bin/env python3
"""
Demo-machine check: privilege escalation cascade (sudo -n → pkexec → sudo TTY).

Run before demo:
  sudo -k                          # clear cached sudo (optional)
  python scripts/test_privilege_fallback.py

Expect: pkexec GUI prompt OR interactive sudo in terminal — not a silent hang.

Simulate minimal image (no pkexec, no TTY):
  python scripts/test_privilege_fallback.py --simulate-no-pkexec
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions import apt_fix


def _probe(*, hide_pkexec: bool) -> apt_fix.PrivilegedRun:
    if hide_pkexec:
        real_which = shutil.which

        def fake_which(name: str) -> str | None:
            if name == "pkexec":
                return None
            return real_which(name)

        with patch.object(shutil, "which", side_effect=fake_which):
            return apt_fix._run_privileged(["true"], timeout=15)
    return apt_fix._run_privileged(["true"], timeout=30)


def main() -> int:
    parser = argparse.ArgumentParser(description="Test apt_fix privilege escalation")
    parser.add_argument(
        "--simulate-no-pkexec",
        action="store_true",
        help="Pretend pkexec is missing (minimal Ubuntu image)",
    )
    args = parser.parse_args()

    print("==> Privilege fallback probe")
    print(f"    stdin TTY:  {sys.stdin.isatty()}")
    print(f"    stdout TTY: {sys.stdout.isatty()}")
    print(f"    sudo:       {shutil.which('sudo') or 'missing'}")
    print(f"    pkexec:     {shutil.which('pkexec') or 'missing'}")
    if args.simulate_no_pkexec:
        print("    (simulating: pkexec missing)")
    print()

    run = _probe(hide_pkexec=args.simulate_no_pkexec)
    print(f"    method:     {run.method or '(none)'}")
    print(f"    argv:       {' '.join(run.argv) if run.argv else '(empty)'}")
    print(f"    ok:         {run.ok}")
    if run.output:
        print(f"    output:     {run.output[:200]}")

    if args.simulate_no_pkexec:
        if run.ok:
            print()
            print("OK  elevation succeeded without pkexec (cached sudo or TTY sudo)")
        elif not apt_fix._has_tty():
            print()
            print("OK  no pkexec + no TTY → failed fast (no hang)")
            print(f"    last method tried: {run.method}")
            return 0
        else:
            print()
            print("NOTE: TTY available — interactive sudo may have been attempted")
            return 0 if not run.ok else 0

    if not run.ok:
        print()
        print("FAIL: could not elevate (approve pkexec or enter sudo password)")
        if not shutil.which("pkexec") and not apt_fix._has_tty():
            print("HINT: no pkexec and no TTY — run from a terminal, not a detached daemon thread")
        return 1

    if run.method == "sudo -n":
        print()
        print("OK  cached sudo worked (sudo -n)")
    elif run.method == "pkexec":
        print()
        print("OK  pkexec GUI elevation worked")
    elif run.method == "sudo":
        print()
        print("OK  interactive sudo worked (TTY prompt)")
    else:
        print()
        print(f"OK  elevation via {run.method}")

    log_line = " ".join(run.argv) if run.argv else "(empty)"
    return 0


if __name__ == "__main__":
    sys.exit(main())
