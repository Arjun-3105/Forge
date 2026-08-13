"""Persistent clipboard history — read, append, clear, browse."""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

HISTORY_FILE = Path(os.getenv("LYNX_CLIP_HISTORY", Path.home() / ".cache" / "lynx" / "clipboard_history.json"))
MAX_ENTRIES = int(os.getenv("LYNX_CLIP_MAX", "50"))
MAX_ENTRY_CHARS = 2000  # truncate individual entries at this length


def _load() -> list[dict]:
    try:
        if HISTORY_FILE.exists():
            return json.loads(HISTORY_FILE.read_text())
    except Exception:
        pass
    return []


def _save(entries: list[dict]) -> None:
    try:
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        HISTORY_FILE.write_text(json.dumps(entries, indent=2))
    except Exception as exc:
        print(f"[cliphistory] save failed: {exc}")


def append(text: str) -> None:
    """Add a new clipboard entry (dedup + cap at MAX_ENTRIES)."""
    text = text.strip()
    if not text:
        return
    entries = _load()
    # Dedup: remove existing identical entry so it bubbles to top
    entries = [e for e in entries if e.get("text", "").strip() != text]
    entries.insert(0, {
        "text": text[:MAX_ENTRY_CHARS],
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
    })
    _save(entries[:MAX_ENTRIES])


def get_all() -> list[dict]:
    return _load()


def clear() -> int:
    """Wipe all history entries. Returns count cleared."""
    entries = _load()
    count = len(entries)
    _save([])
    return count


def clear_clipboard() -> bool:
    """Clear the system clipboard content (Wayland + X11 fallback)."""
    from session_env import desktop_env
    env = desktop_env()
    for cmd in [
        ["wl-copy", "--clear"],
        ["xclip", "-selection", "clipboard", "/dev/null"],
    ]:
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=3, env=env)
            if proc.returncode == 0:
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            continue
    # Last resort: copy empty string
    try:
        subprocess.run(
            ["wl-copy", "--trim-newline"],
            input=b"",
            timeout=3,
            capture_output=True,
            env=env,
        )
        return True
    except Exception:
        return False


def format_history_for_menu(entries: list[dict]) -> list[str]:
    """Format entries as one-line menu items for wofi/zenity."""
    lines = []
    for i, e in enumerate(entries, 1):
        ts = e.get("ts", "")
        preview = e.get("text", "").replace("\n", " ")[:80]
        lines.append(f"{i:02d}  {ts}  │  {preview}")
    return lines
