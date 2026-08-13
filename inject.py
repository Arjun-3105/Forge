"""Write result to clipboard and simulate paste via ydotool."""

from __future__ import annotations

import os
import subprocess
import threading
import time


PASTE_DELAY = float(os.getenv("LYNX_PASTE_DELAY", "5.0"))
KEY_DELAY_MS = int(os.getenv("LYNX_KEY_DELAY_MS", "12"))
AUTO_PASTE = os.getenv("LYNX_AUTO_PASTE", "1").lower() not in ("0", "false", "no")


def copy_text(text: str) -> bool:
    """Copy text to clipboard using wl-copy or xclip."""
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

    # Fallback to xclip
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
                "-d", str(KEY_DELAY_MS),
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


def _notify(title: str, body: str, urgency: str = "normal", timeout_ms: int = 4000) -> None:
    """Send a desktop notification — does not raise."""
    try:
        from notify import send
        send(title, body, urgency=urgency, timeout_ms=timeout_ms)
    except Exception:
        pass


def inject(
    text: str,
    do_paste: bool = True,
    delay: float | None = None,
    *,
    prefer_type: bool = False,
    cancel: threading.Event | None = None,
) -> bool:
    """
    Copy result to clipboard, then show a countdown notification.
    User clicks the target window during the countdown — paste fires automatically.
    If AUTO_PASTE=0, just copies without pasting.
    """
    if not copy_text(text):
        return False

    if not do_paste or not AUTO_PASTE:
        _notify(
            "Lynx — Copied",
            "Result added to clipboard. Press Ctrl+V to paste.",
            timeout_ms=5000,
        )
        print("Lynx: copied to clipboard (press Ctrl+V to paste)")
        return True

    wait = delay if delay is not None else PASTE_DELAY

    # 1.5s settle: give any zenity/wofi dialog time to close before countdown starts
    SETTLE = 1.5
    settle_end = time.time() + SETTLE
    while time.time() < settle_end:
        if cancel and cancel.is_set():
            return True
        time.sleep(0.1)

    # Show the "click your window" prompt — countdown starts NOW
    _notify(
        "Lynx — Click target window!",
        f"Result copied. Click where to paste — auto-pasting in {wait:.0f}s…",
        urgency="critical",
        timeout_ms=int(wait * 1000) + 500,
    )
    print(f"Lynx: click target window — auto-pasting in {wait:.1f}s…")

    # Countdown — check cancel every 0.1s
    deadline = time.time() + wait
    while time.time() < deadline:
        if cancel and cancel.is_set():
            _notify("Lynx — Cancelled", "Paste cancelled. Result still on clipboard.")
            print("Lynx: paste cancelled — result still on clipboard")
            return True
        remaining = deadline - time.time()
        time.sleep(min(0.1, remaining))

    if cancel and cancel.is_set():
        _notify("Lynx — Cancelled", "Paste cancelled. Result still on clipboard.")
        return True

    # Fire paste
    if prefer_type:
        if type_text(text):
            print("Lynx: typed via ydotool ✓")
            return True
        # fall through to Ctrl+V
    if paste_keys():
        print("Lynx: pasted via Ctrl+V ✓")
        return True

    # ydotool failed — result is still on clipboard
    _notify(
        "Lynx — Paste Failed",
        "Auto-paste failed. Press Ctrl+V manually — result is still on clipboard.",
        urgency="critical",
        timeout_ms=6000,
    )
    print("Lynx: ydotool paste failed — result still on clipboard, use Ctrl+V")
    return False
