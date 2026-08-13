"""Git diff to Conventional Commit message generator action."""

from __future__ import annotations

import subprocess
from config import create_llm_client


def run(text: str = "") -> str:
    diff_text = text.strip()
    if not diff_text:
        try:
            res = subprocess.run(["git", "diff", "HEAD"], capture_output=True, text=True, timeout=5)
            diff_text = res.stdout.strip()
        except Exception:
            pass

    if not diff_text:
        return "feat: update project files"

    llm = create_llm_client()
    resp = llm["raw_client"].chat.completions.create(
        model=llm["model"],
        messages=[
            {
                "role": "system",
                "content": "Generate a clean Conventional Commit message (e.g., feat(core): ..., fix(api): ...) based on the git diff. Return ONLY the commit message string, no markdown.",
            },
            {"role": "user", "content": f"Git diff:\n{diff_text[:4000]}"},
        ],
    )
    return resp.choices[0].message.content.strip()

