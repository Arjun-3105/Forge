"""Explain code snippet action."""

from __future__ import annotations

from config import create_llm_client


def run(text: str) -> str:
    if not text or not text.strip():
        return "No code provided to explain."

    llm = create_llm_client()
    resp = llm["client"].chat.completions.create(
        model=llm["model"],
        messages=[
            {
                "role": "system",
                "content": "You are a senior software developer. Explain what this code snippet does concisely in plain text (no markdown fences, max 500 characters).",
            },
            {"role": "user", "content": f"Code snippet:\n{text[:3000]}"},
        ],
    )
    return resp.choices[0].message.content.strip()
