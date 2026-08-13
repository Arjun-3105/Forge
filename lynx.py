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
    ocr_parser = subparsers.add_parser("ocr", help="Extract code/text from screenshot in clipboard (Gemini Vision)")
    ocr_parser.add_argument("--file", type=str, default=None, help="Optional PNG file path instead of clipboard")

    rephrase_parser = subparsers.add_parser("rephrase", help="Rephrase selected clipboard text")
    rephrase_parser.add_argument("instruction", type=str, help="Editing instruction (e.g. 'make formal')")

    apt_parser = subparsers.add_parser("aptfix", help="Fix broken apt-get / GPG key error")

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

    elif args.command == "ocr":
        from actions import ocr

        if args.file:
            with open(args.file, "rb") as f:
                png_bytes = f.read()
            res = ocr.extract_text(png_bytes)
        else:
            res = ocr.run()
        print(f"\nExtracted OCR Text:\n{res}")
        return 0

    elif args.command == "rephrase":
        from actions import rephrase
        from watcher import ClipboardWatcher

        cw = ClipboardWatcher()
        clip = cw.read_now()
        res = rephrase.run(args.instruction, clipboard=clip)
        print(f"\nRephrased Text:\n{res}")
        return 0

    elif args.command == "aptfix":
        from actions import apt_fix
        from watcher import ClipboardWatcher

        cw = ClipboardWatcher()
        clip = cw.read_now()
        res = apt_fix.run(clip or "")
        print(f"\nAPT Fix Result:\n{res}")
        return 0

    else:
        if len(sys.argv) == 1:
            return voice.main()
        parser.print_help()
        return 0



if __name__ == "__main__":
    sys.exit(main())
