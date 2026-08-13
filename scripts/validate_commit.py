#!/usr/bin/env python3
"""CI-style check: commit action generates valid Conventional Commit messages."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions.commit import generate_commit

# Minimal but realistic git diff
SAMPLE_DIFF = """\
diff --git a/auth/token.py b/auth/token.py
index a1b2c3d..d4e5f6a 100644
--- a/auth/token.py
+++ b/auth/token.py
@@ -10,6 +10,12 @@ def get_token(user_id: str) -> str:
     payload = {"sub": user_id}
     return jwt.encode(payload, SECRET_KEY, algorithm="HS256")
+
+def refresh_token(user_id: str) -> str:
+    \"\"\"Issue a refreshed JWT with a new expiry.\"\"\"\n+    payload = {"sub": user_id, "exp": time.time() + 3600}
+    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")
"""

# Conventional Commit types
VALID_TYPES = ("feat", "fix", "docs", "style", "refactor", "perf", "test", "chore", "build", "ci")


def main() -> int:
    failures = 0

    try:
        msg = generate_commit(SAMPLE_DIFF)

        if not msg or not msg.strip():
            print("FAIL commit: empty output")
            return 1

        if "```" in msg:
            print(f"FAIL commit: contains markdown fences → {msg[:80]}")
            failures += 1
        elif len(msg.splitlines()) > 3:
            print(f"FAIL commit: too many lines ({len(msg.splitlines())}) — must be 1-2 lines")
            failures += 1
        elif not any(msg.lower().startswith(t) for t in VALID_TYPES):
            print(f"FAIL commit: doesn't start with a Conventional Commit type → {msg[:80]}")
            failures += 1
        else:
            print(f"OK  commit: {msg.strip()}")

    except Exception as exc:
        print(f"FAIL commit: {exc}")
        failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
