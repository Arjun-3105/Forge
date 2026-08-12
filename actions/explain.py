"""State-grounded error explanation and config diff risk-check."""

from __future__ import annotations

import re
import subprocess
from typing import Literal

from pydantic import BaseModel, Field

from config import STATE_TIMEOUT, create_llm_client

Mode = Literal["error", "diffrisk"]

MAX_OUTPUT_CHARS = 800


class ExplainResponse(BaseModel):
    explanation: str = Field(..., description="Plain text, no markdown fences")
    system_fact_used: str = Field(
        ..., description="One real system fact referenced in the explanation"
    )


class DiffRiskResponse(BaseModel):
    explanation: str = Field(..., description="Plain text risk summary")
    risky_lines: list[str] = Field(default_factory=list)
    is_risky: bool = False


def _shell_out(cmd: list[str], timeout: int | None = None) -> str:
    timeout = timeout or STATE_TIMEOUT
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return ((proc.stdout or "") + (proc.stderr or "")).strip()[:2000]
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return ""


def gather_system_state(error_text: str) -> dict[str, str]:
    """Pull live system facts relevant to the error."""
    state: dict[str, str] = {}

    # Always grab a process snapshot (capped)
    ps = _shell_out(["ps", "aux", "--sort=-%mem"])
    if ps:
        state["processes"] = "\n".join(ps.splitlines()[:15])

    # Service names mentioned in error
    for match in re.finditer(r"(\w+\.service)", error_text):
        svc = match.group(1)
        status = _shell_out(["systemctl", "status", svc, "--no-pager", "-l"])
        if status:
            state[f"systemctl_{svc}"] = status[:800]

    # Package names (dpkg/apt errors)
    for match in re.finditer(r"package '([^']+)'", error_text):
        pkg = match.group(1)
        info = _shell_out(["dpkg", "-l", pkg])
        if info:
            state[f"dpkg_{pkg}"] = info[:400]

    for match in re.finditer(r"(\w[\w.-]+):\s*(Depends|Breaks|Conflicts)", error_text):
        pkg = match.group(1)
        info = _shell_out(["dpkg", "-l", pkg])
        if info and f"dpkg_{pkg}" not in state:
            state[f"dpkg_{pkg}"] = info[:400]

    return state


def explain_error(text: str) -> str:
    state = gather_system_state(text)
    state_block = "\n\n".join(f"[{k}]\n{v}" for k, v in state.items()) or "(state unavailable)"

    llm = create_llm_client()
    resp: ExplainResponse = llm["client"].chat.completions.create(
        model=llm["model"],
        response_model=ExplainResponse,
        messages=[
            {
                "role": "system",
                "content": (
                    "Explain terminal errors concisely for a Linux user. "
                    "You MUST reference at least one real system fact from the "
                    "provided live state. No markdown fences. Max 600 characters. "
                    "Be specific: name the service, package, or process involved."
                ),
            },
            {
                "role": "user",
                "content": f"Error output:\n{text[:3000]}\n\nLive system state:\n{state_block}",
            },
        ],
    )
    out = resp.explanation.strip()
    if len(out) > MAX_OUTPUT_CHARS:
        out = out[: MAX_OUTPUT_CHARS - 3] + "..."
    fact = resp.system_fact_used.strip()
    if fact:
        return f"[Grounded: {fact}]\n\n{out}"
    return out


def check_diff_risk(diff_text: str) -> str:
    llm = create_llm_client()
    resp: DiffRiskResponse = llm["client"].chat.completions.create(
        model=llm["model"],
        response_model=DiffRiskResponse,
        messages=[
            {
                "role": "system",
                "content": (
                    "Review config file diffs (.bashrc, nginx, systemd units, etc.) "
                    "for security/operational risk. Flag: permission widen (chmod 777, "
                    "PermitRootLogin yes), disabled safety checks, world-writable paths, "
                    "credential exposure, firewall disables. Plain text only, no markdown."
                ),
            },
            {"role": "user", "content": f"Diff to review:\n{diff_text[:4000]}"},
        ],
    )
    lines = [resp.explanation.strip()]
    if resp.risky_lines:
        lines.append("")
        lines.append("Risky lines:")
        for line in resp.risky_lines[:10]:
            lines.append(f"  • {line}")
    if resp.is_risky:
        lines.insert(0, "⚠ RISK DETECTED")
    out = "\n".join(lines)
    if len(out) > MAX_OUTPUT_CHARS:
        out = out[: MAX_OUTPUT_CHARS - 3] + "..."
    return out


def run(text: str, mode: Mode = "error") -> str:
    """Handler entry point."""
    if mode == "diffrisk":
        return check_diff_risk(text)
    return explain_error(text)
