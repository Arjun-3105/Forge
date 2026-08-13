"""Desktop notifications using notify-send / libnotify."""

from __future__ import annotations

import subprocess


def _send(title: str, body: str = "", icon: str = "dialog-information", urgency: str = "normal") -> None:
    try:
        cmd = ["notify-send", "-a", "Lynx", "-i", icon, "-u", urgency, title]
        if body:
            cmd.append(body)
        subprocess.run(cmd, timeout=3, capture_output=True)
    except Exception:
        print(f"[Lynx Notify] {title}: {body}")


def detected(label: str) -> None:
    _send("Lynx Action Detected", label, icon="edit-find")


def error(msg: str) -> None:
    _send("Lynx Error", msg, icon="dialog-error", urgency="critical")


def success(title: str, subtitle: str = "") -> None:
    _send(f"Lynx ✓ {title}", subtitle, icon="emblem-default")


def working(msg: str) -> None:
    _send("Lynx Working...", msg, icon="emblem-synchronizing")
