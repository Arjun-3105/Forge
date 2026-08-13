"""Clipboard read-on-demand and Unix-socket hotkey listener."""

from __future__ import annotations

import os
import socket
import subprocess
import threading
import time
from typing import Callable

from config import SOCKET_PATH

TriggerCallback = Callable[[], None]

# Reading primary selection while the user is dragging to select breaks terminals.
READ_PRIMARY = os.getenv("LYNX_READ_PRIMARY", "1").lower() not in ("0", "false", "no")


def _read_clipboard_text(*, include_primary: bool = True) -> str | None:
    """
    Read plain text from clipboard; optionally fall back to primary selection.
    Only call include_primary=True on explicit hotkey — never in a background loop.
    """
    from session_env import desktop_env
    env = desktop_env()

    # 1. Clipboard (Ctrl+C / explicit copy)
    for cmd in [
        ["wl-paste", "--no-newline"],
        ["wl-paste", "--type", "text/plain", "--no-newline"],
    ]:
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                timeout=2,
                env=env,
            )
            if proc.returncode == 0 and proc.stdout:
                txt = proc.stdout.decode("utf-8", errors="ignore").strip()
                if txt:
                    return txt
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
            pass

    # 2. Primary selection (mouse highlight) — only on hotkey, not while polling
    if include_primary and READ_PRIMARY:
        for cmd in [
            ["wl-paste", "--primary", "--no-newline"],
            ["wl-paste", "--primary", "--type", "text/plain", "--no-newline"],
        ]:
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    timeout=2,
                    env=env,
                )
                if proc.returncode == 0 and proc.stdout:
                    txt = proc.stdout.decode("utf-8", errors="ignore").strip()
                    if txt:
                        return txt
            except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
                pass

    # 3. Fallback to xclip / xsel clipboard
    for cmd in [
        ["xclip", "-o", "-selection", "clipboard"],
        ["xclip", "-o", "-selection", "primary"],
        ["xsel", "-o", "-b"],
        ["xsel", "-o", "-p"],
    ]:
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                timeout=2,
                env=env,
            )
            if proc.returncode == 0 and proc.stdout:
                txt = proc.stdout.decode("utf-8", errors="ignore").strip()
                if txt:
                    return txt
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
            pass

    return None




class ClipboardWatcher:
    """Read clipboard on hotkey only — no background polling (avoids breaking selection)."""

    def __init__(self):
        self._last_text: str | None = None

    def get_text(self) -> str | None:
        return self._last_text

    def read_now(self) -> str | None:
        text = _read_clipboard_text(include_primary=True)
        if text is not None:
            self._last_text = text
            try:
                import cliphistory
                cliphistory.append(text)
            except Exception:
                pass
        return self._last_text

    def start(self) -> None:
        pass  # intentional — read on hotkey only

    def stop(self) -> None:
        pass


class HotkeySocketServer:
    """Listen on a Unix socket; GNOME hotkey client sends a trigger byte."""

    def __init__(
        self,
        on_trigger: TriggerCallback,
        socket_path: str = SOCKET_PATH,
    ):
        self.on_trigger = on_trigger
        self.socket_path = socket_path
        self._running = False
        self._thread: threading.Thread | None = None
        self._server: socket.socket | None = None

    def start(self) -> None:
        if self._running:
            return
        if os.path.exists(self.socket_path):
            os.unlink(self.socket_path)
        self._running = True
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._server:
            try:
                self._server.close()
            except OSError:
                pass
        if os.path.exists(self.socket_path):
            try:
                os.unlink(self.socket_path)
            except OSError:
                pass
        if self._thread:
            self._thread.join(timeout=2)

    def _serve(self) -> None:
        self._server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._server.bind(self.socket_path)
        self._server.listen(5)
        os.chmod(self.socket_path, 0o660)
        self._server.settimeout(1.0)

        while self._running:
            try:
                conn, _ = self._server.accept()
                with conn:
                    conn.recv(64)
                self.on_trigger()
            except socket.timeout:
                continue
            except OSError:
                if self._running:
                    time.sleep(0.5)


def send_trigger(socket_path: str = SOCKET_PATH) -> bool:
    """Client: notify daemon that hotkey was pressed."""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.connect(socket_path)
            sock.sendall(b"trigger")
        return True
    except OSError as exc:
        print(f"Lynx daemon not running? ({exc})")
        return False
