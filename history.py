"""Last 8 Lynx actions — local JSON ring, no cross-action linking."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

MAX_ENTRIES = 8
MAX_FIELD = 240

_DEFAULT_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "lynx"
HISTORY_PATH = Path(os.environ.get("LYNX_HISTORY_PATH", _DEFAULT_DIR / "history.json"))


def _truncate(value: str) -> str:
    text = (value or "").replace("\r", " ").strip()
    if len(text) <= MAX_FIELD:
        return text
    return text[: MAX_FIELD - 1] + "…"


def _load() -> list[dict]:
    try:
        raw = HISTORY_PATH.read_text(encoding="utf-8")
        data = json.loads(raw)
        if isinstance(data, list):
            return data[-MAX_ENTRIES:]
    except (OSError, json.JSONDecodeError):
        pass
    return []


def _save(entries: list[dict]) -> None:
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = HISTORY_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(entries[-MAX_ENTRIES:], ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, HISTORY_PATH)
    try:
        os.chmod(HISTORY_PATH, 0o600)
    except OSError:
        pass


def log(keyword: str, input_text: str, output: str, success: bool = True) -> None:
    """Append one action; keep only the last 8."""
    entries = _load()
    entries.append(
        {
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "keyword": keyword,
            "success": bool(success),
            "input": _truncate(input_text),
            "output": _truncate(output),
        }
    )
    _save(entries)


def format_recent(n: int = MAX_ENTRIES) -> str:
    entries = _load()[-max(1, n) :]
    if not entries:
        return "No recent Lynx actions."
    lines = []
    for i, entry in enumerate(reversed(entries), 1):
        mark = "✓" if entry.get("success") else "✗"
        keyword = entry.get("keyword") or "?"
        preview = entry.get("output") or entry.get("input") or ""
        preview = preview.splitlines()[0] if preview else ""
        lines.append(f"{i}. {mark} {keyword}  {preview}")
    return "\n".join(lines)
