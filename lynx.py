#!/usr/bin/env python3
"""Lynx Unified CLI — Grounded System Action Engine & Push-to-Talk Voice Interface."""

from __future__ import annotations

import argparse
import sys
import voice


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Lynx Grounded System Engine & Hands-Free Voice Interface",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # 1. Voice subcommand
    voice_parser = subparsers.add_parser("voice", help="Push-to-talk hands-free voice command")
    voice_parser.add_argument(
        "--provider",
        choices=["groq", "gemini"],
        default=None,
        help="STT Provider (groq or gemini)",
    )
    voice_parser.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Record fixed duration in seconds",
    )
    voice_parser.add_argument(
        "--file",
        type=str,
        default=None,
        help="Transcribe existing WAV file",
    )

    # 2. Wakeword subcommand
    wake_parser = subparsers.add_parser("wakeword", help="Start zero-hogging 'Hey Lynx' / 'Hey Google' listener loop")
    wake_parser.add_argument(
        "--provider",
        choices=["groq", "gemini"],
        default=None,
        help="STT Provider for cloud transcription",
    )

    # 3. Daemon subcommand
    daemon_parser = subparsers.add_parser("daemon", help="Run background hotkey & tray daemon")
    daemon_parser.add_argument(
        "--with-wakeword",
        action="store_true",
        help="Enable background 'Hey Lynx' wake-word listener inside daemon process",
    )

    # 4. Quick action subcommands (shell, error, aptfix, etc.)
    shell_parser = subparsers.add_parser("shell", help="Generate and run shell command")
    shell_parser.add_argument("query", type=str, help="Natural language command description")

    error_parser = subparsers.add_parser("error", help="Explain terminal error")
    error_parser.add_argument("text", nargs="?", type=str, default="", help="Error message text")

    args = parser.parse_args()

    if args.command == "voice":
        cmd_args = ["voice.py"]
        if args.provider:
            cmd_args.extend(["--provider", args.provider])
        if args.duration:
            cmd_args.extend(["--duration", str(args.duration)])
        if args.file:
            cmd_args.extend(["--file", args.file])
        sys.argv = cmd_args
        return voice.main()

    elif args.command == "wakeword":
        sys.argv = ["voice.py", "--wakeword"]
        if args.provider:
            sys.argv.extend(["--provider", args.provider])
        return voice.main()

    elif args.command == "daemon":
        import daemon

        sys.argv = ["daemon.py"]
        if args.with_wakeword:
            sys.argv.append("--with-wakeword")
        return daemon.main()

    elif args.command == "shell":
        from actions import shellgen

        res = shellgen.run(args.query)
        print(f"\nGenerated Shell Command:\n{res}")
        return 0

    elif args.command == "error":
        from actions import explain

        err_text = args.text
        if not err_text and not sys.stdin.isatty():
            err_text = sys.stdin.read()
        res = explain.run(err_text, mode="error")
        print(f"\nError Diagnosis:\n{res}")
        return 0

    else:
        # Default: show help or run voice push-to-talk if no subcommand given
        if len(sys.argv) == 1:
            return voice.main()
        parser.print_help()
        return 0


if __name__ == "__main__":
    sys.exit(main())
