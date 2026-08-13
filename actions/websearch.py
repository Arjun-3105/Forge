"""Quick web search action (DuckDuckGo)."""

from __future__ import annotations

import re
import warnings

# Filler words spoken in voice queries that hurt search quality
_FILLER_RE = re.compile(
    r"\b(bro|dude|yo|hey|please|tell me|give me|show me|"
    r"can you|could you|i want to know|what is|whats|"
    r"how to|how do i|help me|search for|look up|find me|"
    r"just|like|um|uh|so|actually|basically|literally)\b",
    re.IGNORECASE,
)


def _clean_query(raw: str) -> str:
    """Strip voice filler words and normalise whitespace."""
    cleaned = _FILLER_RE.sub(" ", raw)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ?,!.")
    return cleaned or raw.strip()


def _get_ddgs():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            from ddgs import DDGS
            return DDGS
        except ImportError:
            from duckduckgo_search import DDGS
            return DDGS


def run(query: str, clipboard: str | None = None) -> str:
    raw = query.strip() or (clipboard or "").strip()
    if not raw:
        return "Please enter a search query."

    clean = _clean_query(raw)
    attempts = [clean]
    # If cleaning changed the query, also try the original as a last resort
    if clean != raw.strip():
        attempts.append(raw.strip())

    DDGS = _get_ddgs()

    try:
        with DDGS() as ddgs:
            for attempt in attempts:
                try:
                    results = list(ddgs.text(attempt, max_results=3))
                except Exception:
                    results = []
                if results:
                    output = [f"Search Results for '{attempt}':\n"]
                    for r in results:
                        title = r.get("title", "")
                        href = r.get("href", r.get("url", ""))
                        body = r.get("body", r.get("snippet", ""))
                        output.append(f"• {title}\n  {href}\n  {body}\n")
                    return "\n".join(output)

            return (
                f"No results found for '{clean}'. "
                "Try rephrasing the query more specifically."
            )
    except Exception as exc:
        return f"Search error: {exc}"
