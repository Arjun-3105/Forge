#!/usr/bin/env python3
"""Lynx daemon — clipboard watch, hotkey socket, tray icon, action routing."""

from __future__ import annotations

import sys
import threading
import time

from confirm import confirm_apt_fix, confirm_quick_run, confirm_shell
from detect import is_high_confidence
from history import format_recent, log
from inject import inject
from notify import detected as notify_detected
from notify import error as notify_error
from notify import success as notify_success
from notify import working as notify_working
from palette import show_palette
from router import resolve, auto_route
from watcher import ClipboardWatcher, HotkeySocketServer


class LynxDaemon:
    STALE_BUSY_SEC = 90

    def __init__(self):
        self.clipboard = ClipboardWatcher()
        self._processing = False
        self._processing_lock = threading.Lock()
        self._processing_since = 0.0
        self._inject_cancel = threading.Event()
        self._tray = None

    def _try_begin(self) -> bool:
        with self._processing_lock:
            if self._processing:
                stale = (
                    self._processing_since
                    and time.time() - self._processing_since > self.STALE_BUSY_SEC
                )
                if stale:
                    print("Lynx: clearing stale busy flag")
                    self._processing = False
                else:
                    return False
            self._processing = True
            self._processing_since = time.time()
            return True

    def _end(self) -> None:
        with self._processing_lock:
            self._processing = False
            self._processing_since = 0.0

    def start(self, with_wakeword: bool = False) -> None:
        self.clipboard.start()
        server = HotkeySocketServer(on_trigger=self.on_hotkey)
        server.start()
        print("Lynx daemon running. Press Super+Shift+T")

        if with_wakeword:
            try:
                from voice import LightweightWakeWordListener

                listener = LightweightWakeWordListener()
                wake_thread = threading.Thread(target=listener.start_listening, daemon=True)
                wake_thread.start()
                print("🎙️ Integrated 'Hey Lynx' zero-resource wake word listener started in daemon background.")
            except Exception as exc:
                print(f"Warning: Failed to start background wake word listener: {exc}")

        self._start_tray()
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            print("\nShutting down...")
            server.stop()
            self.clipboard.stop()

    def _start_tray(self) -> None:
        try:
            import gi

            gi.require_version("Gtk", "3.0")
            gi.require_version("AyatanaAppIndicator3", "0.1")
            from gi.repository import AyatanaAppIndicator3 as AppIndicator
            from gi.repository import Gtk

            menu = Gtk.Menu()

            trigger = Gtk.MenuItem(label="Open palette (Super+Shift+T)")
            trigger.connect("activate", lambda _: self.on_hotkey())
            menu.append(trigger)

            history_item = Gtk.MenuItem(label="Show recent actions")
            history_item.connect("activate", lambda _: self._show_history())
            menu.append(history_item)

            menu.append(Gtk.SeparatorMenuItem())

            quit_item = Gtk.MenuItem(label="Quit Lynx")
            quit_item.connect("activate", lambda _: Gtk.main_quit())
            menu.append(quit_item)
            menu.show_all()

            indicator = AppIndicator.Indicator.new(
                "lynx-ubuntu",
                "edit-paste",
                AppIndicator.IndicatorCategory.APPLICATION_STATUS,
            )
            indicator.set_status(AppIndicator.IndicatorStatus.ACTIVE)
            indicator.set_title("Lynx — Select anything. Trigger a command.")
            indicator.set_menu(menu)
            self._tray = indicator
        except (ImportError, ValueError) as exc:
            print(f"(Tray icon unavailable: {exc})")

    def _show_result_dialog(self, title: str, text: str) -> None:
        import os
        import subprocess
        import tempfile

        from session_env import desktop_env

        try:
            with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fh:
                fh.write(text)
                body_path = fh.name
            subprocess.run(
                [
                    "zenity",
                    "--info",
                    f"--title={title}",
                    f"--filename={body_path}",
                    "--width=560",
                    "--height=360",
                ],
                timeout=120,
                env=desktop_env(),
            )
            os.unlink(body_path)
        except Exception as exc:
            print(f"\n{'=' * 60}\n{title}\n{text}\n{'=' * 60}")
            print(f"(zenity failed: {exc})")

    def _finish_aptfix(self, result) -> None:
        """aptfix runs elevated commands itself — never paste into the terminal."""
        from actions import apt_fix

        display = apt_fix.format_result(result)
        headline = result.message.splitlines()[0]

        if result.fixed:
            notify_success("Lynx aptfix ✓", headline.replace("✓ ", ""))
            print(f"\n{'=' * 60}\n✓ LYNX APTFIX SUCCESS\n{headline}\n{'=' * 60}\n")
        else:
            notify_error(f"aptfix failed: {headline[:180]}")
            print(f"\n{'=' * 60}\n✗ LYNX APTFIX FAILED\n{display}\n{'=' * 60}\n")

        self._show_result_dialog("Lynx — aptfix", display)
        log("aptfix", "", display, success=result.fixed)
        print(f"Lynx [aptfix]: {headline}")

    def _show_history(self) -> None:
        text = format_recent(8)
        try:
            import subprocess

            subprocess.run(
                ["zenity", "--info", "--title=Lynx History", f"--text={text}", "--width=520"],
                timeout=30,
            )
        except Exception:
            print(text)

    def on_hotkey(self) -> None:
        print("Lynx: hotkey received")
        # Cancel any pending ydotool paste from a previous action
        self._inject_cancel.set()
        if not self._try_begin():
            notify_error("Already processing — wait a moment (or try again in ~5s)")
            return
        self._inject_cancel.clear()
        threading.Thread(target=self._handle_trigger, daemon=True).start()

    def _handle_trigger(self) -> None:
        try:
            self._run_action()
        except Exception as exc:
            print(f"Lynx error: {exc}")
            notify_error(str(exc)[:120])
            log("error", "", str(exc), success=False)
        finally:
            self._end()
            print("Lynx: ready")

    def _run_action(self) -> None:
        text = self.clipboard.read_now()
        detection = auto_route(text)

        keyword: str | None = None
        extra_input: str | None = None

        if detection and is_high_confidence(detection):
            notify_detected(detection.label)
            if confirm_quick_run(detection.label, detection.reason):
                keyword = detection.keyword
            else:
                # Esc on quick-run → open full palette (one dialog, not stacked)
                keyword, extra_input = show_palette(
                    preselect=detection.keyword,
                    detection=detection,
                    clipboard_text=text,
                )
        else:
            preselect = detection.keyword if detection else None
            keyword, extra_input = show_palette(
                preselect=preselect,
                detection=detection,
                clipboard_text=text,
            )

        if keyword is None:
            print("Lynx: cancelled")
            return

        route = resolve(keyword)
        if route is None:
            notify_error(f"Unknown action: {keyword}")
            return

        if route.needs_clipboard and (not text or not text.strip()):
            notify_error("Select text first, then press Super+Shift+T")
            return

        if keyword == "aptfix":
            from actions import apt_fix

            key_id = apt_fix._extract_key_id(text or "")
            if key_id and not confirm_apt_fix(key_id):
                notify_success("aptfix", "(cancelled)")
                return
            notify_working("aptfix — one password prompt")
            try:
                fix_result = apt_fix.fix(text or "")
            except Exception as exc:
                notify_error(str(exc)[:120])
                log("aptfix", text or "", str(exc), success=False)
                return
            self._finish_aptfix(fix_result)
            return

        notify_working(route.label)

        try:
            if route.needs_clipboard and route.needs_input:
                if not extra_input:
                    notify_error("No input provided")
                    return
                result = route.handler(extra_input, clipboard=text)
            elif route.needs_clipboard:
                result = route.handler(text)
            elif route.needs_input:
                if not extra_input:
                    notify_error("No input provided")
                    return
                result = route.handler(extra_input, clipboard=text)
            else:
                result = route.handler(text or "")

        except Exception as exc:
            notify_error(str(exc)[:120])
            log(keyword, text or extra_input or "", str(exc), success=False)
            return

        if not result:
            notify_error("No output produced")
            log(keyword, text or extra_input or "", "", success=False)
            return

        do_paste = True
        if keyword == "shell":
            if result.startswith("# Blocked"):
                do_paste = False
            elif not confirm_shell(result):
                do_paste = False
                notify_success("shell", "(copied only)")

        # Run inject in background so result display / dialogs don't race the countdown
        def _inject_bg():
            ok = inject(
                result,
                do_paste=do_paste,
                prefer_type=(keyword == "shell"),
                cancel=self._inject_cancel,
            )
            if do_paste and not ok:
                notify_error("Paste failed — result still on clipboard, press Ctrl+V")

        inj_thread = threading.Thread(target=_inject_bg, daemon=True)
        inj_thread.start()

        notify_success(keyword, f"({len(result)} chars)")
        log(keyword, text or extra_input or "", result, success=True)
        print(f"Lynx [{keyword}]: done ({len(result)} chars)")


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Lynx Daemon — Hotkey, Clipboard & Voice Assistant")
    parser.add_argument(
        "--with-wakeword",
        "--wakeword",
        action="store_true",
        dest="with_wakeword",
        help="Enable background 'Hey Lynx' zero-resource wake word listener alongside daemon",
    )

    args = parser.parse_args()

    daemon = LynxDaemon()
    daemon.start(with_wakeword=args.with_wakeword)
    return 0


if __name__ == "__main__":
    sys.exit(main())
