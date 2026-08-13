"""Lynx action history logger."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

HISTORY_FILE = Path.home() / ".config" / "lynx" / "history.json"


def _ensure_dir() -> None:
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)


def log(action: str, text: str, result: str, success: bool = True) -> None:
    _ensure_dir()
    history = load_history()
    entry = {
        "timestamp": time.time(),
        "time_str": time.strftime("%Y-%m-%d %H:%M:%S"),
        "action": action,
        "input": text[:200] if text else "",
        "result": result[:300] if result else "",
        "success": success,
    }
    history.insert(0, entry)
    history = history[:100]  # keep last 100 entries

    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as fh:
            json.dump(history, fh, indent=2)
    except Exception as exc:
        print(f"Failed to save Lynx history: {exc}")


def load_history() -> list[dict[str, Any]]:
    if not HISTORY_FILE.exists():
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return []


def format_recent(limit: int = 8) -> str:
    history = load_history()[:limit]
    if not history:
        return "No recent Lynx actions recorded."

    lines = ["<b>Recent Lynx Actions:</b>\n"]
    for idx, item in enumerate(history, 1):
        status = "✓" if item.get("success", True) else "✗"
        action = item.get("action", "unknown")
        time_str = item.get("time_str", "")
        res_preview = item.get("result", "").replace("\n", " ")[:60]
        lines.append(f"{idx}. [{time_str}] {status} <b>{action}</b>: {res_preview}")
    return "\n".join(lines)
