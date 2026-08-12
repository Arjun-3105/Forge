"""Deterministic apt GPG/PPA diagnose and fix — no LLM."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

# Bundled keyring fallback for demo networks (specs §9)
BUNDLED_KEYRINGS = Path(__file__).resolve().parent.parent / "assets" / "keyrings"


@dataclass
class AptFixResult:
    diagnosed: bool
    fixed: bool
    message: str
    commands_run: list[str]


@dataclass
class PrivilegedRun:
    ok: bool
    output: str
    method: str | None  # "sudo -n", "pkexec", "sudo"
    argv: list[str]  # exact argv executed (last attempt if all failed)


# Known repo URL fragment → GPG key (demo + common PPAs)
_KNOWN_REPO_KEYS: dict[str, str] = {
    "download.docker.com": "7EA0A9C3F273FCD8",
    "lynx-demo-broken": "7EA0A9C3F273FCD8",
    "lynx-demo-broken": "7EA0A9C3F273FCD8",
}

_KEYID_PATTERNS = [
    re.compile(r"NO_PUBKEY\s+([0-9A-Fa-f]{8,16})"),
    re.compile(r"NO_PUBKEY\s*([0-9A-Fa-f]{8,16})"),
    re.compile(r"public key is not available:?\s*NO_PUBKEY\s+([0-9A-Fa-f]{8,16})", re.I),
    re.compile(r"signatures couldn't be verified.*?NO_PUBKEY\s+([0-9A-Fa-f]{8,16})", re.S | re.I),
    re.compile(r"GPG error:.*?NO_PUBKEY\s+([0-9A-Fa-f]{8,16})", re.S | re.I),
    re.compile(r"EXPKEYSIG\s+([0-9A-Fa-f]{8,16})"),
    re.compile(r"BADSIG\s+([0-9A-Fa-f]{8,16})"),
    re.compile(r"([0-9A-Fa-f]{16})\s+(?:not|could not)", re.I),
]

_PPA_PATTERNS = [
    re.compile(r"ppa\.launchpad\.net/([^/\s]+)/([^/\s]+)", re.I),
    re.compile(r"deb\s+\S+\s+ppa\.launchpad\.net/([^/\s]+)/([^/\s]+)", re.I),
]


def is_apt_error(text: str) -> bool:
    """True if clipboard looks like apt GPG/signature failure (not Lynx's own messages)."""
    if not text or not text.strip():
        return False
    lower = text.lower()
    # Don't re-trigger on Lynx's own diagnostic output
    if "could not extract key id" in lower or "could not extract a gpg key" in lower:
        return False
    if "copy the full apt-get update output" in lower:
        return False
    if lower.startswith("commands run:"):
        return False

    gpg_markers = (
        "no_pubkey",
        "gpg error:",
        "signatures couldn't be verified",
        "public key is not available",
        "the repository",
        "is not signed",
        "expkeysig",
        "badsig",
    )
    if not any(m in lower for m in gpg_markers):
        return False

    # Real apt output usually has repo URL, InRelease, or W:/E: prefixed lines
    apt_context = (
        "inrelease",
        "release.gpg",
        "apt-get",
        "sources.list",
        "deb [",
        "download.",
        "ppa.launchpad.net",
        "linux/ubuntu",
    )
    if any(c in lower for c in apt_context):
        return True
    if re.search(r"^[WE]:", text, re.M):
        return True
    return "no_pubkey" in lower


def _extract_key_id(text: str) -> str | None:
    for pattern in _KEYID_PATTERNS:
        match = pattern.search(text)
        if match:
            return match.group(1).upper()

    # Fallback: known repo → key mapping (demo docker repro)
    lower = text.lower()
    for repo_fragment, key_id in _KNOWN_REPO_KEYS.items():
        if repo_fragment in lower:
            return key_id.upper()

    # Last resort: any 16-char hex that looks like a GPG key ID in apt output
    if "gpg" in lower or "pubkey" in lower or "inrelease" in lower:
        for match in re.finditer(r"\b([0-9A-Fa-f]{16})\b", text):
            candidate = match.group(1).upper()
            if not candidate.startswith("0000"):
                return candidate
    return None


def _extract_ppa_name(text: str) -> str | None:
    for pattern in _PPA_PATTERNS:
        match = pattern.search(text)
        if match:
            user, repo = match.group(1), match.group(2)
            return f"{user}-{repo}".replace(".", "-")
    return None


def _run(cmd: list[str], timeout: int = 60) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        return proc.returncode == 0, output.strip()
    except subprocess.TimeoutExpired:
        return False, f"Command timed out: {' '.join(cmd)}"
    except FileNotFoundError:
        return False, f"Command not found: {cmd[0]}"


def _has_tty() -> bool:
    """True when launched from a real terminal (interactive sudo can prompt)."""
    return sys.stdin.isatty() and sys.stdout.isatty()


def _run_interactive(argv: list[str], timeout: int = 60) -> tuple[bool, str]:
    """Run with inherited stdio so sudo can prompt — never use capture_output here."""
    try:
        proc = subprocess.run(argv, timeout=timeout, text=True)
        return proc.returncode == 0, ""
    except subprocess.TimeoutExpired:
        return False, f"Command timed out: {' '.join(argv)}"
    except FileNotFoundError:
        return False, f"Command not found: {argv[0]}"


def _run_privileged(cmd: list[str], timeout: int = 60) -> PrivilegedRun:
    """
    Run a command with elevation.
    Order: cached sudo → pkexec (GUI) → interactive sudo (TTY only).
    Skips interactive sudo when no TTY (daemon/service) to avoid silent hangs.
    """
    attempts: list[tuple[str, list[str], bool]] = []
    if shutil.which("sudo"):
        attempts.append(("sudo -n", ["sudo", "-n", *cmd], False))
    if shutil.which("pkexec"):
        attempts.append(("pkexec", ["pkexec", *cmd], False))
    if shutil.which("sudo") and _has_tty():
        attempts.append(("sudo", ["sudo", *cmd], True))

    last_out = ""
    last_argv: list[str] = []
    last_method: str | None = None

    for method, argv, interactive in attempts:
        last_method = method
        last_argv = argv
        if interactive:
            ok, out = _run_interactive(argv, timeout=timeout)
        else:
            ok, out = _run(argv, timeout=timeout)
        last_out = out
        if ok:
            return PrivilegedRun(True, out, method, argv)

    return PrivilegedRun(False, last_out, last_method, last_argv)


def _shell_quote(value: str) -> str:
    return "'" + value.replace("'", "'\"'\"'") + "'"


def _run_privileged_bash(lines: list[str], timeout: int = 180) -> PrivilegedRun:
    """Run a shell script under a single elevation (one password prompt)."""
    script = "set -e\n" + "\n".join(lines)
    return _run_privileged(["bash", "-c", script], timeout=timeout)


def _log_bash_script(run: PrivilegedRun, lines: list[str], note: str = "") -> str:
    """Log the elevated bash block that actually ran."""
    inner = "; ".join(lines)
    prefix = run.method or "elevate"
    line = f"{prefix} bash -c { _shell_quote('set -e; ' + inner)}"
    if note:
        return f"{line}  # {note}"
    return line


def _find_keyring_for_key(key_id: str) -> Path | None:
    keyrings = Path("/etc/apt/keyrings")
    if not keyrings.is_dir():
        return None
    for keyring in keyrings.glob("*.gpg"):
        ok, out = _run(
            ["gpg", "--no-default-keyring", f"--keyring={keyring}", "--list-keys", key_id]
        )
        if ok and key_id[-8:].upper() in out.upper():
            return keyring
    return None


def _guess_keyring_name(text: str, key_id: str) -> str:
    ppa = _extract_ppa_name(text)
    if ppa:
        return ppa
    return f"lynx-key-{key_id[-8:].lower()}"


def _extract_repo_url(text: str) -> str | None:
    """Extract repo URL from apt error output."""
    match = re.search(r"(https?://[^\s'\"]+)", text)
    return match.group(1).rstrip("/") if match else None


def _find_signed_by_keyring(text: str) -> Path | None:
    """
    Find the keyring path referenced by signed-by= in sources.list.d
    for the repo mentioned in the apt error.
    """
    repo_url = _extract_repo_url(text)
    search_dirs = [Path("/etc/apt/sources.list.d"), Path("/etc/apt")]
    files: list[Path] = []
    for d in search_dirs:
        if d.is_dir():
            files.extend(d.glob("*.list"))
            files.extend(d.glob("*.sources"))

    for list_file in files:
        try:
            content = list_file.read_text()
        except OSError:
            continue
        if repo_url and repo_url not in content:
            continue
        match = re.search(r"signed-by=([^\s\]\]]+)", content)
        if match:
            return Path(match.group(1))
    return None


def _resolve_keyring_path(text: str, key_id: str) -> Path:
    """Pick the keyring path apt actually expects for this error."""
    existing = _find_keyring_for_key(key_id)
    if existing:
        return existing
    signed_by = _find_signed_by_keyring(text)
    if signed_by:
        return signed_by
    name = _guess_keyring_name(text, key_id)
    return Path(f"/etc/apt/keyrings/{name}.gpg")


def _bundled_keyring_path(key_id: str) -> Path | None:
    """Look for a pre-cached keyring bundle matching this key ID."""
    if not BUNDLED_KEYRINGS.is_dir():
        return None
    suffix = key_id[-8:].lower()
    for path in BUNDLED_KEYRINGS.glob("*.gpg"):
        if suffix in path.stem.lower() or key_id.lower() in path.stem.lower():
            return path
    return None


def _keyring_has_key(keyring_path: Path, key_id: str) -> bool:
    ok, out = _run(
        ["gpg", "--no-default-keyring", f"--keyring={keyring_path}", "--list-keys", key_id]
    )
    return ok and key_id[-8:].upper() in out.upper()


def _import_from_bundle(
    bundle: Path, dest: Path, key_id: str, *, rerun_update: bool
) -> tuple[bool, str, list[str]]:
    """Copy bundled keyring and optionally verify — single password prompt."""
    lines = [
        f"mkdir -p {_shell_quote(str(dest.parent))}",
        f"install -m 644 {_shell_quote(str(bundle))} {_shell_quote(str(dest))}",
    ]
    if rerun_update:
        lines.append("apt-get update -y")

    run = _run_privileged_bash(lines, timeout=180)
    logs = [_log_bash_script(run, lines, "bundled fallback")]

    if run.ok:
        msg = (
            f"✓ Fixed GPG key {key_id} — apt-get update succeeded."
            if rerun_update
            else f"Installed bundled keyring to {dest}."
        )
        return True, msg, logs

    if _keyring_has_key(dest, key_id):
        return False, (
            f"Key {key_id} installed to {dest} but apt-get update failed:\n{run.output}\n"
            "Check duplicate apt sources: grep -rl download.docker.com /etc/apt/sources.list.d/"
        ), logs

    return False, run.output or "Bundled keyring install failed", logs


def _recv_key(keyring_path: Path, key_id: str, *, rerun_update: bool) -> tuple[bool, str, list[str]]:
    """Fetch key from keyservers inside one elevated bash script."""
    keyring_q = _shell_quote(str(keyring_path))
    recv_block = (
        f"imported=0; "
        f"for s in keyserver.ubuntu.com hkps://keyserver.ubuntu.com hkps://keys.openpgp.org; do "
        f"if gpg --no-default-keyring --keyring={keyring_q} --keyserver \"$s\" --recv-keys {key_id}; then "
        f"imported=1; break; fi; "
        f"done; "
        f"test \"$imported\" -eq 1"
    )
    lines = [f"mkdir -p {_shell_quote(str(keyring_path.parent))}", recv_block]
    if rerun_update:
        lines.append("apt-get update -y")

    run = _run_privileged_bash(lines, timeout=180)
    logs = [_log_bash_script(run, lines)]

    if run.ok:
        msg = (
            f"✓ Fixed GPG key {key_id} — apt-get update succeeded."
            if rerun_update
            else f"Imported GPG key {key_id} to {keyring_path}."
        )
        return True, msg, logs

    if _keyring_has_key(keyring_path, key_id):
        return False, (
            f"Key {key_id} imported to {keyring_path} but apt-get update failed:\n{run.output}"
        ), logs

    return False, run.output or f"Failed to fetch key {key_id}", logs


def fix(text: str, rerun_update: bool = True) -> AptFixResult:
    commands_run: list[str] = []

    if not is_apt_error(text):
        return AptFixResult(
            diagnosed=False,
            fixed=False,
            message="Input does not look like an apt-get GPG/signature error.",
            commands_run=commands_run,
        )

    key_id = _extract_key_id(text)
    if not key_id:
        return AptFixResult(
            diagnosed=True,
            fixed=False,
            message=(
                "Detected apt GPG error but could not extract key ID.\n"
                "Copy the FULL apt-get update output — must include a line like:\n"
                "  NO_PUBKEY 7EA0A9C3F273FCD8\n"
                "Run: bash repro.sh   then copy ALL lines from the error."
            ),
            commands_run=commands_run,
        )

    keyring_path = _resolve_keyring_path(text, key_id)

    # Demo path: bundled keyring first → one password prompt, no keyserver round-trips
    bundle = _bundled_keyring_path(key_id)
    if bundle:
        ok, msg, logs = _import_from_bundle(bundle, keyring_path, key_id, rerun_update=rerun_update)
        commands_run.extend(logs)
        if ok:
            return AptFixResult(True, True, msg, commands_run)
        return AptFixResult(True, False, f"Bundled keyring install failed: {msg}", commands_run)

    ok, msg, logs = _recv_key(keyring_path, key_id, rerun_update=rerun_update)
    commands_run.extend(logs)
    if ok:
        return AptFixResult(True, True, msg, commands_run)
    return AptFixResult(
        True, False,
        f"Failed to fetch key {key_id}: {msg}\n"
        f"Tip: run bash scripts/cache_demo_keyring.sh for offline demo.",
        commands_run,
    )


def format_result(result: AptFixResult) -> str:
    lines = [result.message]
    if result.commands_run:
        lines.append("")
        lines.append("Commands run:")
        for cmd in result.commands_run:
            lines.append(f"  {cmd}")
    return "\n".join(lines)


def run(text: str) -> str:
    return format_result(fix(text))
