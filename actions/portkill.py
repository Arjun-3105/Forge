"""Kill process running on a port action."""

from __future__ import annotations

import re
import subprocess


def run(text: str) -> str:
    match = re.search(r"(\d+)", text)
    if not match:
        return "Error: Please specify a valid port number (e.g. 8080)"

    port = match.group(1)
    try:
        res = subprocess.run(["fuser", f"{port}/tcp"], capture_output=True, text=True, timeout=5)
        pids = res.stdout.strip()
        if not pids:
            return f"No active process found running on port :{port}."

        kill_res = subprocess.run(["fuser", "-k", f"{port}/tcp"], capture_output=True, text=True, timeout=5)
        return f"Successfully killed process on port :{port} (PIDs: {pids})."
    except Exception as exc:
        return f"Failed to kill port :{port}: {exc}"
