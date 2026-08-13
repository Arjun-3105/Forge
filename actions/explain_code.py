"""Explain code snippet action."""

from __future__ import annotations

from config import create_llm_client


def run(text: str, clipboard: str | None = None) -> str:
    code = (text or clipboard or "").strip()
    if not code:
        return "No code provided to explain."

    llm = create_llm_client()
    resp = llm["raw_client"].chat.completions.create(
        model=llm["model"],
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a senior software developer. Explain what this code "
                    "snippet does concisely in plain text (no markdown fences, max 500 characters)."
                ),
            },
            {"role": "user", "content": f"Code snippet:\n{code[:3000]}"},
        ],
    )
    return resp.choices[0].message.content.strip()
