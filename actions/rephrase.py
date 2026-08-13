"""Rephrase/edit text with custom instructions action."""

from __future__ import annotations

from config import create_llm_client


def run(instruction: str, clipboard: str | None = None) -> str:
    text = (clipboard or "").strip()
    instruction = (instruction or "").strip()
    if not instruction:
        return "Please provide rephrase instructions (e.g. 'make formal', 'shorten', 'fix grammar')."
    if not text:
        return "No text found in clipboard to rephrase."

    llm = create_llm_client()
    resp = llm["raw_client"].chat.completions.create(
        model=llm["model"],
        messages=[
            {
                "role": "system",
                "content": (
                    f"Rephrase and edit the provided text according to these instructions: "
                    f"'{instruction}'. Output ONLY the rephrased text, no preamble."
                ),
            },
            {"role": "user", "content": f"Text to edit:\n{text[:3000]}"},
        ],
    )
    return resp.choices[0].message.content.strip()
