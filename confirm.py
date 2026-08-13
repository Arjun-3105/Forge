"""Zenity dialog confirmation helpers for apt-fix, quick-run, and shell commands."""

from __future__ import annotations

import os
import subprocess


def _zenity_question(title: str, text: str) -> bool:
    try:
        res = subprocess.run(
            [
                "zenity",
                "--question",
                f"--title={title}",
                f"--text={text}",
                "--width=450",
            ],
            timeout=30,
        )
        return res.returncode == 0
    except Exception:
        # Default to True in non-interactive CLI environments
        return True


def confirm_apt_fix(key_id: str) -> bool:
    return _zenity_question(
        "Lynx — Confirm APT Fix",
        f"Repair broken repository GPG key: '{key_id}'?\nThis will run 'apt-key adv' and 'apt-get update'.",
    )


def confirm_quick_run(label: str, reason: str) -> bool:
    return _zenity_question(
        "Lynx — Auto-Detect Action",
        f"Trigger recommended action?\n\n<b>{label}</b>\n<i>Reason: {reason}</i>",
    )


def confirm_shell(cmd: str) -> bool:
    # Display shell command to user before executing/typing
    short_cmd = cmd[:300] + ("..." if len(cmd) > 300 else "")
    return _zenity_question(
        "Lynx — Confirm Shell Command",
        f"Execute/Inject generated shell command?\n\n<tt>{short_cmd}</tt>",
    )
