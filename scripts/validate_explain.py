#!/usr/bin/env python3
"""CI-style check: explain modes produce valid output."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions.explain import check_diff_risk, explain_error

SAMPLE_ERROR = """
Failed to start nginx.service: Unit nginx.service failed to load.
Job for nginx.service failed because the control process exited with error code.
"""

SAMPLE_SAFE_DIFF = """
--- a/test.conf
+++ b/test.conf
@@ -1,3 +1,3 @@
-server_name localhost;
+server_name example.com;
 listen 80;
"""

SAMPLE_RISKY_DIFF = """
--- a/sshd_config
+++ b/sshd_config
@@ -1,3 +1,4 @@
-PermitRootLogin no
+PermitRootLogin yes
+PasswordAuthentication yes
"""


def main() -> int:
    failures = 0

    try:
        out = explain_error(SAMPLE_ERROR)
        if len(out) > 800:
            print(f"FAIL error: output too long ({len(out)} chars)")
            failures += 1
        elif "```" in out:
            print("FAIL error: contains markdown fences")
            failures += 1
        else:
            print(f"OK  error: {out[:80]}...")
    except Exception as exc:
        print(f"FAIL error: {exc}")
        failures += 1

    try:
        safe = check_diff_risk(SAMPLE_SAFE_DIFF)
        risky = check_diff_risk(SAMPLE_RISKY_DIFF)

        # A true false-positive: output claims something IS risky (⚠ or [RISK] prefix)
        # "No risks detected" should NOT count as flagging the diff as risky
        _safe_flagged = any(
            marker in safe for marker in ["⚠", "[RISK]", "RISK FOUND", "risky", "dangerous", "WARNING"]
        )
        _risky_flagged = (
            "PermitRootLogin" in risky
            or "permitrootlogin" in risky.lower()
            or any(m in risky for m in ["⚠", "[RISK]", "risky", "WARNING", "danger"])
        )

        if _safe_flagged:
            print(f"FAIL diffrisk: flagged safe diff → {safe[:100]}")
            failures += 1
        elif not _risky_flagged:
            print(f"FAIL diffrisk: missed risky diff → {risky[:100]}")
            failures += 1
        else:
            print(f"OK  diffrisk safe: no false positive")
            print(f"OK  diffrisk risky: {risky[:80]}...")
    except Exception as exc:
        print(f"FAIL diffrisk: {exc}")
        failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
