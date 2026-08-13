"""Quick web search action (DuckDuckGo)."""

from __future__ import annotations

def run(query: str, clipboard: str | None = None) -> str:
    search_term = query.strip() or (clipboard or "").strip()
    if not search_term:
        return "Please enter a search query."

    try:
        from duckduckgo_search import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(search_term, max_results=3))
            if not results:
                return f"No DuckDuckGo results found for '{search_term}'."
            output = [f"Search Results for '{search_term}':\n"]
            for r in results:
                output.append(f"• {r.get('title')}\n  {r.get('href')}\n  {r.get('body')}\n")
            return "\n".join(output)
    except Exception as exc:
        return f"DuckDuckGo search error ({exc}). Try searching online for '{search_term}'."
