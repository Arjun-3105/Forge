"""Map hotkey + typed keyword → handler + mode."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from actions import apt_fix, commit, explain, explain_code, journal, jsonfmt, ocr, portkill, rephrase, shellgen, transform, websearch
import cliphistory
from detect import Detection, detect

HandlerFn = Callable[..., str]


@dataclass
class Route:
    keyword: str
    label: str
    handler: HandlerFn
    needs_clipboard: bool
    needs_input: bool
    mode: str | None = None
    auto_detect: bool = False
    icon: str = "edit-paste"


ROUTES: list[Route] = [
    Route(
        keyword="explaincode",
        label="Explain code snippet (what it means & how it works)",
        handler=lambda text, **_: explain_code.run(text),
        needs_clipboard=True,
        needs_input=False,
        auto_detect=True,
        icon="help-about",
    ),
    Route(
        keyword="commit",
        label="Git diff → Conventional Commit message",
        handler=lambda text, **_: commit.run(text),
        needs_clipboard=False,
        needs_input=False,
        auto_detect=True,
        icon="vcs-commit",
    ),
    Route(
        keyword="journal",
        label="Debug systemd service logs via journalctl",
        handler=lambda text, **_: journal.run(text),
        needs_clipboard=True,
        needs_input=False,
        auto_detect=True,
        icon="utilities-system-monitor",
    ),
    Route(
        keyword="json",
        label="Clean & pretty-print (or fix) JSON",
        handler=lambda text, **_: jsonfmt.run(text),
        needs_clipboard=True,
        needs_input=False,
        auto_detect=True,
        icon="text-x-generic",
    ),
    Route(
        keyword="rephrase",
        label="Rephrase / edit text with custom instructions",
        handler=rephrase.run,
        needs_clipboard=True,
        needs_input=True,
        icon="edit-select-all",
    ),
    Route(
        keyword="search",
        label="Quick web search (DuckDuckGo) — clipboard auto-fills query",
        handler=websearch.run,
        needs_clipboard=False,
        needs_input=True,
        icon="system-search",
    ),
    Route(
        keyword="portkill",
        label="Kill process running on a port (e.g. :8080)",
        handler=lambda text, **_: portkill.run(text),
        needs_clipboard=True,
        needs_input=False,
        auto_detect=True,
        icon="process-stop",
    ),
    Route(
        keyword="shell",
        label="Natural language → shell command",
        handler=shellgen.run,
        needs_clipboard=False,
        needs_input=True,
        icon="utilities-terminal",
    ),
    Route(
        keyword="error",
        label="Explain this error (state-grounded)",
        handler=lambda text, **_: explain.run(text, mode="error"),
        needs_clipboard=True,
        needs_input=False,
        mode="error",
        auto_detect=True,
        icon="dialog-warning",
    ),
    Route(
        keyword="diffrisk",
        label="Config/diff risk-check",
        handler=lambda text, **_: explain.run(text, mode="diffrisk"),
        needs_clipboard=True,
        needs_input=False,
        mode="diffrisk",
        auto_detect=True,
        icon="security-high",
    ),
    Route(
        keyword="csv",
        label="Clipboard → CSV",
        handler=lambda text, **_: transform.run(text, mode="csv"),
        needs_clipboard=True,
        needs_input=False,
        mode="csv",
        auto_detect=True,
        icon="x-office-spreadsheet",
    ),
    Route(
        keyword="flashcards",
        label="Flashcard generator (3 Q/A pairs)",
        handler=lambda text, **_: transform.run(text, mode="flashcards"),
        needs_clipboard=True,
        needs_input=False,
        mode="flashcards",
        icon="accessories-dictionary",
    ),
    Route(
        keyword="aptfix",
        label="Fix broken apt-get (GPG/PPA)",
        handler=lambda text, **_: apt_fix.run(text),
        needs_clipboard=True,
        needs_input=False,
        auto_detect=True,
        icon="system-software-update",
    ),
    Route(
        keyword="ocr",
        label="Extract code/text from screenshot (Gemini OCR)",
        handler=lambda text, **_: ocr.run(text),
        needs_clipboard=False,  # the image lives in the clipboard, not text
        needs_input=False,
        icon="camera-photo",
    ),
    Route(
        keyword="clipclear",
        label="Clear clipboard + wipe history",
        handler=lambda text, **_: _do_clipclear(),
        needs_clipboard=False,
        needs_input=False,
        icon="edit-clear",
    ),
    Route(
        keyword="cliphistory",
        label="Browse & restore clipboard history",
        handler=lambda text, **_: _do_cliphistory(text),
        needs_clipboard=False,
        needs_input=False,
        icon="document-open-recent",
    ),
]


def _do_clipclear() -> str:
    count = cliphistory.clear()
    cliphistory.clear_clipboard()
    return f"Clipboard cleared. {count} history entries wiped."


def _do_cliphistory(selected_line: str) -> str:
    """If called with a selected menu line, copy that entry back to clipboard."""
    if selected_line and "│" in selected_line:
        text = selected_line.split("│", 1)[1].strip()
        # Find full text from history by matching preview
        for e in cliphistory.get_all():
            if e["text"].replace("\n", " ")[:80] == text:
                text = e["text"]
                break
        from inject import copy_text
        copy_text(text)
        return f"Restored to clipboard: {text[:120]}"
    # Return formatted list as the result for display
    entries = cliphistory.get_all()
    if not entries:
        return "Clipboard history is empty."
    lines = cliphistory.format_history_for_menu(entries)
    return "\n".join(lines)


KEYWORD_MAP = {r.keyword: r for r in ROUTES}


def resolve(keyword: str) -> Route | None:
    return KEYWORD_MAP.get(keyword.strip().lower())


def menu_labels(detection: Detection | None = None) -> list[str]:
    labels = []
    for r in ROUTES:
        suffix = ""
        if detection and detection.keyword == r.keyword:
            pct = int(detection.confidence * 100)
            suffix = f"  ★ detected ({pct}%)"
        labels.append(f"{r.keyword} — {r.label}{suffix}")
    return labels


def auto_route(clipboard: str | None) -> Detection | None:
    """Smart auto-detect best action from clipboard."""
    return detect(clipboard)
