"""Smart clipboard auto-detection — the hackathon differentiator."""

from __future__ import annotations

import re
from dataclasses import dataclass

from actions import apt_fix


@dataclass
class Detection:
    keyword: str
    label: str
    confidence: float  # 0.0–1.0
    reason: str


# Terminal / Python / systemd error signals
_ERROR_MARKERS = [
    r"\bTraceback \(most recent call last\)",
    r"\bError:",
    r"\bException:",
    r"\bFAILED\b",
    r"systemctl.*failed",
    r"\bE: ",
    r"command not found",
    r"No such file or directory",
    r"Permission denied",
    r"segfault",
    r"core dumped",
    r"nginx.*error",
    r"Job for .* failed",
]

# Git/config diff signals
_DIFF_MARKERS = [
    r"^--- a/",
    r"^\+\+\+ b/",
    r"^@@ -\d+",
    r"^diff --git ",
    r"PermitRootLogin",
    r"chmod ",
    r"^\[Unit\]",
    r"^\[Service\]",
]

# Tabular / messy data → CSV candidate
_CSV_MARKERS = [
    r"\t",  # tabs
    r"\s{2,}\w",  # space-aligned columns
    r"^\w+\s+\d+\s+\w+",  # name age city patterns
]


def detect(text: str | None) -> Detection | None:
    if not text or not text.strip():
        return None

    t = text.strip()
    scores: list[Detection] = []

    if apt_fix.is_apt_error(t):
        key = apt_fix._extract_key_id(t)
        conf = 0.95 if key else 0.85
        scores.append(Detection("aptfix", "apt GPG/PPA error", conf, "NO_PUBKEY / GPG error"))

    if re.search(r"^diff --git |^--- a/|^\+\+\+ b/", t, re.M):
        scores.append(Detection("commit", "git diff", 0.94, "Git diff detected"))

    if re.search(r"systemctl|Job for .* failed|\.service\b|journalctl", t, re.I):
        scores.append(Detection("journal", "systemd service log", 0.91, "Systemd service signal"))

    if (t.startswith("{") and t.endswith("}")) or (t.startswith("[") and t.endswith("]")):
        scores.append(Detection("json", "JSON / data dict", 0.89, "JSON structure detected"))

    if re.search(r"Address already in use|EADDRINUSE|port\s+\d{2,5}\s+is\s+in\s+use|:(?:8080|3000|8000|5000|4000)\b", t, re.I):
        scores.append(Detection("portkill", "port conflict", 0.92, "Port conflict / Address in use"))

    error_hits = sum(1 for p in _ERROR_MARKERS if re.search(p, t, re.I | re.M))
    if error_hits >= 1:
        conf = min(0.5 + error_hits * 0.12, 0.92)
        # Don't double-count pure apt errors as generic errors
        if not apt_fix.is_apt_error(t):
            scores.append(Detection("error", "terminal error", conf, f"{error_hits} error signal(s)"))

    diff_hits = sum(1 for p in _DIFF_MARKERS if re.search(p, t, re.M))
    if diff_hits >= 2:
        conf = min(0.55 + diff_hits * 0.1, 0.9)
        # Boost above commit (0.94) when security-sensitive keywords are present
        _SECURITY_KEYWORDS = [
            r"PermitRootLogin\s+yes", r"PasswordAuthentication\s+yes",
            r"chmod\s+777", r"chmod\s+0?666", r"AllowUsers\s+root",
            r"NOPASSWD", r"StrictModes\s+no", r"IgnoreRhosts\s+no",
        ]
        if any(re.search(kw, t, re.I) for kw in _SECURITY_KEYWORDS):
            conf = 0.96  # beats commit (0.94)
        scores.append(Detection("diffrisk", "config/diff", conf, f"{diff_hits} diff signal(s)"))

    if _looks_tabular(t):
        scores.append(Detection("csv", "tabular data", 0.7, "columns/tabs detected"))

    if not scores:
        return None

    return max(scores, key=lambda d: d.confidence)


def _looks_tabular(text: str) -> bool:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) < 2:
        return False
    hits = sum(1 for p in _CSV_MARKERS if re.search(p, text, re.M))
    if hits >= 2:
        return True
    # Multiple lines with similar whitespace structure
    space_cols = sum(1 for ln in lines if re.search(r"\S+\s{2,}\S+", ln))
    return space_cols >= len(lines) * 0.6


def is_high_confidence(det: Detection | None, threshold: float = 0.88) -> bool:
    return det is not None and det.confidence >= threshold
