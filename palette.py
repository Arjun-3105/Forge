"""Command palette — wofi (dark cyber) primary, zenity fallback."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from detect import Detection
from router import ROUTES, menu_labels

PALETTE_TIMEOUT = 45

_ASSETS = Path(__file__).parent / "assets"
_WOFI_CSS = str(_ASSETS / "wofi.css")
_WOFI_CONF = str(_ASSETS / "wofi.ini")


def _gui_env() -> dict[str, str]:
    from session_env import desktop_env
    return desktop_env()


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

    hint = "⚡ Lynx — Select action"
    if detection:
        hint = f"⚡ Lynx ★ {detection.label} detected"

    keyword = _pick_keyword(labels, default_idx, hint)
    if keyword is None:
        return None, None

    route = next((r for r in ROUTES if r.keyword == keyword), None)
    if route is None:
        return None, None

    # cliphistory shows a second picker with history entries
    if keyword == "cliphistory":
        return _show_cliphistory_picker()

    if route.needs_clipboard and (not clipboard_text or not clipboard_text.strip()):
        from notify import error as notify_error
        notify_error("Select text first, then press Super+Shift+T")
        return None, None

    extra_input: str | None = None
    if route.needs_input:
        # For search: pre-fill with clipboard text as default query
        prefill = ""
        if keyword == "search" and clipboard_text and clipboard_text.strip():
            prefill = clipboard_text.strip()

        extra_input = _text_entry(
            f"Lynx — {route.label}",
            "Describe what you want:" if keyword != "search" else "Search query:",
            prefill=prefill,
        )
        if extra_input is None:
            return None, None

    return keyword, extra_input


def _show_cliphistory_picker() -> tuple[str | None, str | None]:
    """Show clipboard history and let user pick an entry to restore."""
    import cliphistory
    entries = cliphistory.get_all()
    if not entries:
        from notify import working
        working("Clipboard history is empty.")
        return None, None

    lines = cliphistory.format_history_for_menu(entries)
    env = _gui_env()

    # Try wofi
    try:
        proc = subprocess.run(
            _wofi_args(
                prompt="🕐 Clipboard history — pick to restore",
                width=800,
                height=500,
            ),
            input="\n".join(lines),
            capture_output=True,
            text=True,
            timeout=PALETTE_TIMEOUT,
            env=env,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            selected = proc.stdout.strip()
            return "cliphistory", selected
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    # Zenity fallback
    try:
        proc = subprocess.run(
            [
                "zenity", "--list",
                "--title=Lynx — Clipboard History",
                "--text=Select entry to restore to clipboard:",
                "--column=History",
                "--width=780", "--height=500",
                *lines,
            ],
            capture_output=True,
            text=True,
            timeout=PALETTE_TIMEOUT,
            env=env,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return "cliphistory", proc.stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    return None, None


def _ordered_labels(labels: list[str], default_idx: int) -> list[str]:
    if default_idx <= 0 or default_idx >= len(labels):
        return labels
    pick = labels[default_idx]
    rest = [label for i, label in enumerate(labels) if i != default_idx]
    return [pick, *rest]


def _wofi_args(
    prompt: str = "⚡ Lynx",
    width: int = 660,
    height: int = 500,
    lines: int = 12,
) -> list[str]:
    args = [
        "wofi",
        "--dmenu",
        "--prompt", prompt,
        "--width", str(width),
        "--height", str(height),
        "--lines", str(lines),
        "--insensitive",
        "--cache-file", "/dev/null",
    ]
    if Path(_WOFI_CSS).exists():
        args += ["--style", _WOFI_CSS]
    if Path(_WOFI_CONF).exists():
        args += ["--conf", _WOFI_CONF]
    return args


def _pick_keyword(
    labels: list[str],
    default_idx: int = 0,
    hint: str = "⚡ Lynx — Select action",
) -> str | None:
    ordered = _ordered_labels(labels, default_idx)
    env = _gui_env()

    # 1. Try styled wofi
    try:
        proc = subprocess.run(
            _wofi_args(prompt=hint),
            input="\n".join(ordered),
            capture_output=True,
            text=True,
            timeout=PALETTE_TIMEOUT,
            env=env,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip().split(" — ", 1)[0].strip()
        if proc.returncode != 0 and "wlr_layer_shell" not in (proc.stderr or "") and "Invalid name" not in (proc.stderr or ""):
            if not proc.stderr:
                return None
    except FileNotFoundError:
        pass
    except subprocess.TimeoutExpired:
        print("Lynx: palette timed out")
        return None

    # 2. zenity list (GNOME fallback)
    try:
        hint_text = hint.replace("⚡ ", "").replace("★ ", "")
        proc = subprocess.run(
            [
                "zenity",
                "--list",
                "--title=Lynx — Command Palette",
                f"--text={hint_text}",
                "--column=Action",
                "--width=640",
                "--height=580",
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


def _text_entry(title: str, prompt: str, prefill: str = "") -> str | None:
    env = _gui_env()

    # Wofi text entry — prepopulate with prefill via piped input
    try:
        proc = subprocess.run(
            _wofi_args(prompt=prompt, width=660, height=80, lines=1),
            input=prefill,   # prefill appears as first item user can edit/overwrite
            capture_output=True,
            text=True,
            timeout=PALETTE_TIMEOUT,
            env=env,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            result = proc.stdout.strip()
            # If user just hit Enter on the prefill line, result == prefill
            return result
        if proc.returncode != 0 and "wlr_layer_shell" not in (proc.stderr or "") and "Invalid name" not in (proc.stderr or ""):
            if not proc.stderr:
                return None
    except FileNotFoundError:
        pass
    except subprocess.TimeoutExpired:
        return None

    # Zenity entry fallback — show prefill as default text
    try:
        zenity_args = [
            "zenity", "--entry",
            f"--title={title}",
            f"--text={prompt}",
            "--width=580",
        ]
        if prefill:
            zenity_args += [f"--entry-text={prefill}"]
        proc = subprocess.run(
            zenity_args,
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
