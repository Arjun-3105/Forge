"""Desktop notifications using notify-send / libnotify."""

from __future__ import annotations

import subprocess


def send(
    title: str,
    body: str = "",
    icon: str = "dialog-information",
    urgency: str = "normal",
    timeout_ms: int = 4000,
) -> None:
    """Send a desktop notification. Falls back to stdout on failure."""
    try:
        cmd = [
            "notify-send",
            "-a", "Lynx",
            "-i", icon,
            "-u", urgency,
            "-t", str(timeout_ms),
            title,
        ]
        if body:
            cmd.append(body)
        subprocess.run(cmd, timeout=3, capture_output=True)
    except Exception:
        print(f"[Lynx Notify] {title}: {body}")


# Convenience aliases kept for backward compatibility
def _send(title: str, body: str = "", icon: str = "dialog-information", urgency: str = "normal") -> None:
    send(title, body, icon=icon, urgency=urgency)


def detected(label: str) -> None:
    send("Lynx Action Detected", label, icon="edit-find")


def error(msg: str) -> None:
    send("Lynx Error", msg, icon="dialog-error", urgency="critical")


def success(title: str, subtitle: str = "") -> None:
    send(f"Lynx ✓ {title}", subtitle, icon="emblem-default")


def working(msg: str) -> None:
    send("Lynx Working...", msg, icon="emblem-synchronizing")
