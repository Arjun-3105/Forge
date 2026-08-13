"""Rephrase/edit text with custom instructions action."""

from __future__ import annotations

from config import create_llm_client


def run(instruction: str, clipboard: str | None = None) -> str:
    text = clipboard or ""
    llm = create_llm_client()
    resp = llm["client"].chat.completions.create(
        model=llm["model"],
        messages=[
            {
                "role": "system",
                "content": f"Rephrase and edit the provided text according to these instructions: '{instruction}'. Output ONLY the rephrased text.",
            },
            {"role": "user", "content": f"Text to edit:\n{text[:3000]}"},
        ],
    )
    return resp.choices[0].message.content.strip()
