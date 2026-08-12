"""Write result to clipboard and simulate paste via ydotool."""

from __future__ import annotations

import os
import subprocess
import threading
import time


PASTE_DELAY = float(os.getenv("LYNX_PASTE_DELAY", "2.0"))
KEY_DELAY_MS = int(os.getenv("LYNX_KEY_DELAY_MS", "12"))
AUTO_PASTE = os.getenv("LYNX_AUTO_PASTE", "1").lower() not in ("0", "false", "no")


def copy_text(text: str) -> bool:
    """Copy text to clipboard using wl-copy or xclip."""
    # Try wl-copy with stdin input and detached output streams
    try:
        proc = subprocess.Popen(
            ["wl-copy", "--trim-newline"],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        proc.communicate(input=text, timeout=3)
        return proc.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        pass

    # Fallback to xclip if wl-copy is unresponsive
    try:
        proc = subprocess.run(
            ["xclip", "-selection", "clipboard"],
            input=text,
            text=True,
            capture_output=True,
            timeout=3,
        )
        return proc.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as exc:
        print(f"clipboard copy failed: {exc}")
        return False


def _primary_line(text: str) -> str:
    """Best line to type — skip # comment lines from shellgen."""
    lines = [
        line.strip()
        for line in text.strip().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    return lines[-1] if lines else text.strip()


def paste_keys() -> bool:
    """Simulate Ctrl+V via ydotool (LEFTCTRL + V)."""
    try:
        proc = subprocess.run(
            [
                "ydotool", "key",
                f"-d", str(KEY_DELAY_MS),
                "29:1", "47:1", "47:0", "29:0",
            ],
            capture_output=True,
            timeout=10,
        )
        return proc.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        print(f"ydotool paste failed: {exc}")
        return False


def type_text(text: str) -> bool:
    """Type text directly — more reliable than Ctrl+V after zenity dialogs."""
    line = _primary_line(text)
    if not line:
        return False
    try:
        proc = subprocess.run(
            ["ydotool", "type", "-d", str(KEY_DELAY_MS), "--", line],
            capture_output=True,
            timeout=max(30, len(line) * KEY_DELAY_MS // 10 + 5),
        )
        return proc.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        print(f"ydotool type failed: {exc}")
        return False


def inject(
    text: str,
    do_paste: bool = True,
    delay: float | None = None,
    *,
    prefer_type: bool = False,
    cancel: threading.Event | None = None,
) -> bool:
    """
    Copy to clipboard, wait for user to focus target window, then inject.
    prefer_type: use ydotool type instead of Ctrl+V (shell commands only).
    cancel: set this event to abort the wait / injection (e.g. second hotkey press).
    """
    if not copy_text(text):
        return False
    if not do_paste:
        return True
    if not AUTO_PASTE:
        print("Lynx: copied to clipboard (LYNX_AUTO_PASTE=0 — press Ctrl+V yourself)")
        return True

    wait = delay if delay is not None else PASTE_DELAY
    print(f"Lynx: click target window — injecting in {wait:.1f}s…")
    try:
        from notify import send

        send(
            "Lynx",
            f"Click where to paste — injecting in {wait:.1f}s…",
            urgency="normal",
            timeout_ms=int(wait * 1000) + 1000,
        )
    except ImportError:
        pass

    deadline = time.time() + wait
    while time.time() < deadline:
        if cancel and cancel.is_set():
            print("Lynx: paste cancelled")
            return True
        time.sleep(min(0.15, deadline - time.time()))

    if cancel and cancel.is_set():
        print("Lynx: paste cancelled")
        return True

    if prefer_type:
        if type_text(text):
            print("Lynx: typed via ydotool")
            return True
        print("Lynx: ydotool type failed — result is on clipboard, use Ctrl+V")
        return False

    if paste_keys():
        print("Lynx: pasted via Ctrl+V")
        return True

    print("Lynx: ydotool paste failed — result is on clipboard, use Ctrl+V")
    return False
