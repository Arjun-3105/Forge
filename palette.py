"""Command palette — wofi (Wayland-native) primary, zenity fallback."""

from __future__ import annotations

import os
import subprocess
import sys

from detect import Detection
from router import ROUTES, menu_labels

PALETTE_TIMEOUT = 45


def _gui_env() -> dict[str, str]:
    return os.environ.copy()


def show_palette(
    preselect: str | None = None,
    detection: Detection | None = None,
    clipboard_text: str | None = None,
) -> tuple[str | None, str | None]:
    """
    Show keyword picker + optional text input.
    Returns (keyword, extra_input) or (None, None) on cancel.
    """
    labels = menu_labels(detection)
    default_idx = 0
    if preselect:
        for i, route in enumerate(ROUTES):
            if route.keyword == preselect:
                default_idx = i
                break

    hint = "Lynx — Select an action"
    if detection:
        hint = f"Lynx ★ {detection.label} detected ({detection.reason})"

    keyword = _pick_keyword(labels, default_idx, hint)
    if keyword is None:
        return None, None

    route = next((r for r in ROUTES if r.keyword == keyword), None)
    if route is None:
        return None, None

    if route.needs_clipboard and (not clipboard_text or not clipboard_text.strip()):
        from notify import error as notify_error

        notify_error("Select text first, then press Super+Shift+T")
        return None, None

    extra_input: str | None = None
    if route.needs_input:
        extra_input = _text_entry(
            f"Lynx — {route.label}",
            "Describe what you want:",
        )
        if extra_input is None:
            return None, None

    return keyword, extra_input


def _ordered_labels(labels: list[str], default_idx: int) -> list[str]:
    if default_idx <= 0 or default_idx >= len(labels):
        return labels
    pick = labels[default_idx]
    rest = [label for i, label in enumerate(labels) if i != default_idx]
    return [pick, *rest]


def _pick_keyword(
    labels: list[str],
    default_idx: int = 0,
    hint: str = "Lynx — Select an action",
) -> str | None:
    ordered = _ordered_labels(labels, default_idx)
    env = _gui_env()

    # 1. wofi (Wayland-native)
    wofi_missing = False
    try:
        proc = subprocess.run(
            [
                "wofi",
                "--dmenu",
                "--prompt",
                hint,
                "--width",
                "620",
                "--height",
                "480",
                "--insensitive",
                "--cache-file",
                "/dev/null",
            ],
            input="\n".join(ordered),
            capture_output=True,
            text=True,
            timeout=PALETTE_TIMEOUT,
            env=env,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip().split(" — ", 1)[0].strip()
        # User cancelled (Esc) — do NOT fall through to zenity
        if proc.returncode != 0:
            print("Lynx: palette cancelled")
            return None
    except FileNotFoundError:
        wofi_missing = True
    except subprocess.TimeoutExpired:
        print("Lynx: palette timed out")
        return None

    # 2. zenity fallback — only when wofi is not installed
    if not wofi_missing:
        return None

    try:
        hint_text = hint.replace("★ ", "")
        proc = subprocess.run(
            [
                "zenity",
                "--list",
                "--title=Lynx — Select anything. Trigger a command.",
                f"--text={hint_text}",
                "--column=Action",
                "--width=600",
                "--height=560",
                *ordered,
            ],
            capture_output=True,
            text=True,
            timeout=PALETTE_TIMEOUT,
            env=env,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip().split(" — ", 1)[0].strip()
        return None
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        print(f"Lynx palette failed: {exc}")
        return None


def _text_entry(title: str, prompt: str) -> str | None:
    env = _gui_env()

    try:
        proc = subprocess.run(
            [
                "wofi",
                "--dmenu",
                "--prompt",
                prompt,
                "--width",
                "540",
                "--lines",
                "1",
                "--cache-file",
                "/dev/null",
            ],
            input="",
            capture_output=True,
            text=True,
            timeout=PALETTE_TIMEOUT,
            env=env,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
        if proc.returncode != 0:
            return None
    except FileNotFoundError:
        pass
    except subprocess.TimeoutExpired:
        return None

    try:
        proc = subprocess.run(
            ["zenity", "--entry", f"--title={title}", f"--text={prompt}", "--width=520"],
            capture_output=True,
            text=True,
            timeout=PALETTE_TIMEOUT,
            env=env,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass
    return None


def _fallback_keyword() -> str | None:
    if not sys.stdin.isatty():
        return None
    print("\nLynx — select action:")
    for i, route in enumerate(ROUTES, 1):
        print(f"  {i}. {route.keyword} — {route.label}")
    try:
        choice = input("Keyword or number: ").strip()
        if choice.isdigit():
            idx = int(choice) - 1
            if 0 <= idx < len(ROUTES):
                return ROUTES[idx].keyword
        if choice in {r.keyword for r in ROUTES}:
            return choice
    except (EOFError, KeyboardInterrupt):
        pass
    return None
