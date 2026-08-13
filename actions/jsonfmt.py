"""Pretty print or fix JSON text action."""

from __future__ import annotations

import json


def run(text: str) -> str:
    if not text or not text.strip():
        return "{}"
    try:
        data = json.loads(text)
        return json.dumps(data, indent=2)
    except Exception:
        # Attempt loose cleanup
        from config import create_llm_client

        llm = create_llm_client()
        resp = llm["client"].chat.completions.create(
            model=llm["model"],
            messages=[
                {
                    "role": "system",
                    "content": "Fix syntax errors in this malformed JSON and return ONLY valid indented JSON format.",
                },
                {"role": "user", "content": text[:3000]},
            ],
        )
        return resp.choices[0].message.content.strip()
