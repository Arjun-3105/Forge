"""Debug systemd logs via journalctl action."""

from __future__ import annotations

import subprocess
from config import create_llm_client


def run(text: str) -> str:
    service = text.strip()
    if not service:
        service = "nginx"

    logs = ""
    try:
        res = subprocess.run(
            ["journalctl", "-u", service, "-n", "30", "--no-pager"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        logs = res.stdout.strip() or res.stderr.strip()
    except Exception:
        logs = f"Logs for {service} unavailable."

    llm = create_llm_client()
    resp = llm["raw_client"].chat.completions.create(
        model=llm["model"],
        messages=[
            {
                "role": "system",
                "content": f"Analyze these systemd journalctl logs for {service}. Give a concise diagnosis in plain text (max 400 chars).",
            },
            {"role": "user", "content": f"Journal logs:\n{logs[:3000]}"},
        ],
    )
    return resp.choices[0].message.content.strip()

