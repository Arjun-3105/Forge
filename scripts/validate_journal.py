#!/usr/bin/env python3
"""CI-style check: journal action extracts cause + fix command from systemd logs."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions.journal import debug_journal

SAMPLE_SYSTEMD_ERROR = """\
Job for nginx.service failed because the control process exited with error code.
See 'systemctl status nginx.service' and 'journalctl -xeu nginx.service' for details.
● nginx.service - A high performance web server
   Loaded: loaded (/lib/systemd/system/nginx.service; enabled)
   Active: failed (Result: exit-code)
  Process: ExecStart=/usr/sbin/nginx -g daemon on; (code=exited, status=1/FAILURE)
"""


def main() -> int:
    failures = 0

    try:
        out = debug_journal(SAMPLE_SYSTEMD_ERROR)

        if not out or not out.strip():
            print("FAIL journal: empty output")
            return 1

        if "```" in out:
            print(f"FAIL journal: contains markdown fences")
            failures += 1
            return failures

        if len(out) > 1200:
            print(f"FAIL journal: output too long ({len(out)} chars)")
            failures += 1

        # Must contain a cause summary
        if "cause" not in out.lower() and "error" not in out.lower() and "fail" not in out.lower():
            print(f"FAIL journal: no cause/error mention → {out[:80]}")
            failures += 1

        # Must contain a fix command (something that looks runnable)
        has_command = any(
            cmd in out for cmd in [
                "systemctl", "journalctl", "nginx", "service",
                "sudo", "apt", "restart", "reload", "fix",
            ]
        )
        if not has_command:
            print(f"FAIL journal: no actionable command in output → {out[:80]}")
            failures += 1

        if not failures:
            lines = out.strip().splitlines()
            print(f"OK  journal: {lines[0][:80]}")
            if len(lines) > 1:
                print(f"OK  journal fix: {lines[-1][:80]}")

    except Exception as exc:
        print(f"FAIL journal: {exc}")
        failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
