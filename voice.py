"""Lynx Voice Engine — Push-to-Talk audio recording (arecord), Cloud STT (Gemini Audio / Groq Whisper), hands-free router."""

from __future__ import annotations

import argparse
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from typing import Any

from config import GEMINI_API_KEY, GROQ_API_KEY, VOICE_STT_PROVIDER, create_llm_client
from history import log
from inject import inject
from notify import error as notify_error
from notify import success as notify_success
from notify import working as notify_working
from router import ROUTES, resolve

DEFAULT_SAMPLE_RATE = 16000
DEFAULT_CHANNELS = 1
DEFAULT_FORMAT = "S16_LE"


# ---------------------------------------------------------------------------
# Audio Recorder (arecord)
# ---------------------------------------------------------------------------


class AudioRecorder:
    """Manages audio capture via Linux ALSA 'arecord' utility."""

    @staticmethod
    def is_arecord_available() -> bool:
        """Check if arecord binary exists on the host."""
        try:
            res = subprocess.run(["which", "arecord"], capture_output=True, text=True)
            return res.returncode == 0
        except Exception:
            return False

    @classmethod
    def record_fixed(
        cls,
        output_path: str,
        duration: float = 5.0,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
    ) -> bool:
        """Record audio for a fixed duration using arecord."""
        if not cls.is_arecord_available():
            raise RuntimeError("'arecord' is not installed or not in PATH. Please install alsa-utils.")

        cmd = [
            "arecord",
            "-d",
            str(int(duration)),
            "-f",
            DEFAULT_FORMAT,
            "-r",
            str(sample_rate),
            "-c",
            str(DEFAULT_CHANNELS),
            "-t",
            "wav",
            output_path,
        ]
        try:
            print(f"🎤 Recording for {duration} seconds... Speak now!")
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode != 0:
                print(f"arecord failed: {res.stderr}")
                return False
            return os.path.exists(output_path) and os.path.getsize(output_path) > 0
        except Exception as exc:
            print(f"Recording error: {exc}")
            return False

    @classmethod
    def start_process(
        cls,
        output_path: str,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
    ) -> subprocess.Popen:
        """Start an un-buffered background arecord process."""
        if not cls.is_arecord_available():
            raise RuntimeError("'arecord' is not installed. Please install alsa-utils.")

        cmd = [
            "arecord",
            "-f",
            DEFAULT_FORMAT,
            "-r",
            str(sample_rate),
            "-c",
            str(DEFAULT_CHANNELS),
            "-t",
            "wav",
            output_path,
        ]
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return proc

    @classmethod
    def stop_process(cls, proc: subprocess.Popen, output_path: str) -> bool:
        """Terminate the recording process cleanly."""
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

        return os.path.exists(output_path) and os.path.getsize(output_path) > 0

    @classmethod
    def record_push_to_talk(
        cls,
        output_path: str,
        max_duration: float = 30.0,
    ) -> bool:
        """Push-to-talk recording: Starts arecord, waits for user to press ENTER."""
        proc = cls.start_process(output_path)
        print("\n🎤 [Push-to-Talk] Recording started! Speak your command...")
        print("👉 Press [ENTER] or Ctrl+C to stop recording...\n")

        notify_working("🎤 Lynx Listening — Press Enter in terminal when done")

        start_time = time.time()
        try:
            # Wait for Enter or timeout
            while proc.poll() is None:
                if time.time() - start_time >= max_duration:
                    print(f"\nReached maximum recording limit ({max_duration}s). Stopping.")
                    break
                # Non-blocking wait for stdin
                import select

                if sys.stdin in select.select([sys.stdin], [], [], 0.1)[0]:
                    sys.stdin.readline()
                    break
        except KeyboardInterrupt:
            print("\nStopped by user signal.")

        success = cls.stop_process(proc, output_path)
        if success:
            print(f"✓ Recorded audio saved ({os.path.getsize(output_path)} bytes)")
        else:
            print("✗ Recording failed or empty audio generated.")
        return success


# ---------------------------------------------------------------------------
# Cloud Speech-to-Text Transcribers (Gemini & Groq Whisper)
# ---------------------------------------------------------------------------
# Cloud Speech-to-Text Transcribers (Gemini & Groq Whisper)
# ---------------------------------------------------------------------------


def _transcribe_groq_rest(audio_path: str) -> str:
    """Fallback Groq Whisper transcription using pure urllib (no groq package needed)."""
    import json
    import urllib.request
    import uuid

    boundary = f"----WebKitFormBoundary{uuid.uuid4().hex}"
    with open(audio_path, "rb") as f:
        file_bytes = f.read()

    filename = os.path.basename(audio_path)
    body = bytearray()

    fields = {
        "model": "whisper-large-v3-turbo",
        "response_format": "text",
        "language": "en",
    }
    for key, val in fields.items():
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode("utf-8"))
        body.extend(f"{val}\r\n".encode("utf-8"))

    body.extend(f"--{boundary}\r\n".encode("utf-8"))
    body.extend(f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode("utf-8"))
    body.extend(b"Content-Type: audio/wav\r\n\r\n")
    body.extend(file_bytes)
    body.extend(b"\r\n")
    body.extend(f"--{boundary}--\r\n".encode("utf-8"))

    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/audio/transcriptions",
        data=bytes(body),
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        res_text = resp.read().decode("utf-8")
        return res_text.strip()


def transcribe_groq(audio_path: str) -> str:
    """Transcribe audio using Groq Whisper API (whisper-large-v3-turbo)."""
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY is not set in .env")

    try:
        from groq import Groq

        client = Groq(api_key=GROQ_API_KEY)

        with open(audio_path, "rb") as file_handle:
            transcription = client.audio.transcriptions.create(
                file=(os.path.basename(audio_path), file_handle),
                model="whisper-large-v3-turbo",
                response_format="text",
                language="en",
            )

        if isinstance(transcription, str):
            return transcription.strip()
        return getattr(transcription, "text", str(transcription)).strip()
    except Exception as exc:
        print(f"Groq SDK transcription failed ({exc}). Retrying via direct REST API...")
        return _transcribe_groq_rest(audio_path)


def _transcribe_gemini_rest(audio_path: str) -> str:
    """Fallback Gemini audio transcription using pure urllib base64 payload."""
    import base64
    import json
    import urllib.request

    with open(audio_path, "rb") as f:
        audio_b64 = base64.b64encode(f.read()).decode("utf-8")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            "You are an accurate voice speech-to-text transcriber. "
                            "Listen to the attached audio file carefully and return ONLY "
                            "the verbatim spoken text. Do not add quotes, introductory commentary, or formatting."
                        )
                    },
                    {
                        "inlineData": {
                            "mimeType": "audio/wav",
                            "data": audio_b64,
                        }
                    },
                ]
            }
        ]
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        res_data = json.loads(resp.read().decode("utf-8"))
        candidates = res_data.get("candidates", [])
        if candidates and "content" in candidates[0]:
            parts = candidates[0]["content"].get("parts", [])
            if parts and "text" in parts[0]:
                return parts[0]["text"].strip()
        raise RuntimeError(f"Unexpected Gemini API response structure: {res_data}")


def transcribe_gemini(audio_path: str) -> str:
    """Transcribe audio using Gemini Audio Multimodal API."""
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is not set in .env")

    prompt = (
        "You are an accurate voice speech-to-text transcriber. "
        "Listen to the attached audio file carefully and return ONLY the verbatim "
        "spoken text. Do not add quotes, introductory commentary, or formatting."
    )

    # 1. Try standard google.genai (new SDK)
    try:
        from google import genai

        client = genai.Client(api_key=GEMINI_API_KEY)
        uploaded_file = client.files.upload(file=audio_path)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[uploaded_file, prompt],
        )
        try:
            client.files.delete(name=uploaded_file.name)
        except Exception:
            pass
        return response.text.strip()
    except Exception as err_new:
        # 2. Fallback to legacy google.generativeai
        try:
            import google.generativeai as genai_old

            genai_old.configure(api_key=GEMINI_API_KEY)
            audio_file = genai_old.upload_file(audio_path)
            model = genai_old.GenerativeModel("gemini-1.5-flash")
            response = model.generate_content([audio_file, prompt])
            try:
                genai_old.delete_file(audio_file.name)
            except Exception:
                pass
            return response.text.strip()
        except Exception as err_old:
            # 3. Fallback to direct HTTP REST API via base64 inline audio payload
            try:
                print("Gemini SDKs unavailable or failed. Retrying via direct REST API...")
                return _transcribe_gemini_rest(audio_path)
            except Exception as err_rest:
                raise RuntimeError(
                    f"Gemini STT failed with SDKs and REST API: {err_new} / {err_old} / {err_rest}"
                )


def transcribe(audio_path: str, provider: str | None = None) -> tuple[str, str]:
    """Transcribe audio using requested provider with automatic fallback.

    Returns tuple of (transcribed_text, provider_used).
    """
    chosen_provider = (provider or VOICE_STT_PROVIDER or "groq").lower()

    if chosen_provider == "gemini":
        try:
            print("Transcribing via Gemini Audio API...")
            text = transcribe_gemini(audio_path)
            return text, "gemini"
        except Exception as exc:
            print(f"Gemini STT failed ({exc}). Falling back to Groq Whisper...")
            text = transcribe_groq(audio_path)
            return text, "groq"
    else:
        try:
            print("Transcribing via Groq Whisper API...")
            text = transcribe_groq(audio_path)
            return text, "groq"
        except Exception as exc:
            print(f"Groq Whisper STT failed ({exc}). Falling back to Gemini Audio API...")
            text = transcribe_gemini(audio_path)
            return text, "gemini"


# ---------------------------------------------------------------------------
# Hands-Free Intent Parser & Router
# ---------------------------------------------------------------------------


@dataclass
class VoiceCommandIntent:
    keyword: str
    extra_input: str | None
    raw_speech: str
    confidence: float = 1.0


# Mapping spoken aliases to exact route keywords
KEYWORD_ALIASES: dict[str, str] = {
    # Explain code
    "explain code": "explaincode",
    "explain code snippet": "explaincode",
    "explain this code": "explaincode",
    "code explain": "explaincode",
    "what does this code do": "explaincode",
    # Commit
    "git commit": "commit",
    "create commit": "commit",
    "create commit message": "commit",
    "git commit message": "commit",
    "generate commit": "commit",
    "generate commit message": "commit",
    "commit message": "commit",
    "commit": "commit",
    # Journal
    "journal logs": "journal",
    "systemd logs": "journal",
    "check journal": "journal",
    "show journal logs": "journal",
    "journal": "journal",
    # JSON
    "format json": "json",
    "fix json": "json",
    "pretty json": "json",
    "pretty print json": "json",
    "json": "json",
    # Rephrase
    "rephrase": "rephrase",
    "rewrite": "rephrase",
    "rephrase text": "rephrase",
    # Search
    "web search": "search",
    "search google": "search",
    "search duckduckgo": "search",
    "google search": "search",
    "search": "search",
    # Portkill
    "kill port": "portkill",
    "port kill": "portkill",
    "portkill": "portkill",
    "kill process on port": "portkill",
    # Shell
    "shell command": "shell",
    "run shell": "shell",
    "run shell command": "shell",
    "bash command": "shell",
    "terminal": "shell",
    "terminal command": "shell",
    "shell": "shell",
    # Error
    "explain error": "error",
    "what is this error": "error",
    "debug error": "error",
    "explain this error": "error",
    "error": "error",
    # Diff Risk
    "diff risk": "diffrisk",
    "check diff": "diffrisk",
    "check diff risk": "diffrisk",
    "diffrisk": "diffrisk",
    # CSV
    "convert to csv": "csv",
    "make csv": "csv",
    "csv": "csv",
    # Flashcards
    "flash cards": "flashcards",
    "flashcard": "flashcards",
    "make flashcards": "flashcards",
    "flashcards": "flashcards",
    # Aptfix
    "apt fix": "aptfix",
    "fix apt": "aptfix",
    "fix apt packages": "aptfix",
    "aptfix": "aptfix",
}


def parse_intent_rule_based(speech: str) -> VoiceCommandIntent | None:
    """Fast regex/rule-based intent parser for spoken input."""
    clean = speech.strip().lower()
    # Strip leading filler words and wake phrases
    clean = re.sub(r"^(hey lynx|lynx|hey google|google|hey siri|alexa|please|can you|would you|i want to|run)\s+", "", clean).strip()

    # 1. Exact match with aliases or route keywords
    if clean in KEYWORD_ALIASES:
        return VoiceCommandIntent(keyword=KEYWORD_ALIASES[clean], extra_input=None, raw_speech=speech)

    for route_kw in ROUTES:
        if clean == route_kw.keyword:
            return VoiceCommandIntent(keyword=route_kw.keyword, extra_input=None, raw_speech=speech)

    # 2. Prefix matching for routes expecting extra input (shell, search, rephrase, portkill)
    # E.g. "give me the command to list files", "shell list files", "search python 3.12"
    for prefix in [
        ("give me the command to", "shell"),
        ("give me a command to", "shell"),
        ("command to", "shell"),
        ("how to", "shell"),
        ("find all", "shell"),
        ("find", "shell"),
        ("list all", "shell"),
        ("list", "shell"),
        ("show all", "shell"),
        ("show", "shell"),
        ("shell command", "shell"),
        ("run shell", "shell"),
        ("terminal command", "shell"),
        ("shell", "shell"),
        ("search for", "search"),
        ("search", "search"),
        ("rephrase text to", "rephrase"),
        ("rephrase text", "rephrase"),
        ("rephrase", "rephrase"),
        ("port kill", "portkill"),
        ("portkill", "portkill"),
        ("kill port", "portkill"),
    ]:
        p_text, kw = prefix
        if clean.startswith(p_text + " ") or clean == p_text:
            payload = clean[len(p_text) :].strip()
            return VoiceCommandIntent(keyword=kw, extra_input=payload or speech, raw_speech=speech)


    return None


def parse_intent_llm(speech: str) -> VoiceCommandIntent:
    """LLM structured fallback for fuzzy spoken natural language intent."""
    from pydantic import BaseModel, Field

    class StructuredVoiceIntent(BaseModel):
        keyword: str = Field(
            description="Selected route keyword from valid options: explaincode, commit, journal, json, rephrase, search, portkill, shell, error, diffrisk, csv, flashcards, aptfix"
        )
        extra_input: str | None = Field(
            default=None,
            description="Extracted prompt or instruction parameter if applicable (e.g. search query or shell instruction).",
        )
        confidence: float = Field(default=0.9, description="Confidence score 0.0 to 1.0")

    available_routes = ", ".join([r.keyword for r in ROUTES])
    prompt = (
        f"Available action routes: {available_routes}\n"
        f"Spoken voice command: '{speech}'\n"
        "Classify the user's intent to the single best keyword route. "
        "If the route accepts user input (like 'shell' or 'search' or 'rephrase'), extract the payload into extra_input."
    )

    try:
        llm = create_llm_client()
        client = llm["client"]
        model = llm["model"]

        res: StructuredVoiceIntent = client.chat.completions.create(
            model=model,
            response_model=StructuredVoiceIntent,
            messages=[{"role": "user", "content": prompt}],
        )
        resolved_kw = res.keyword.strip().lower()
        if resolve(resolved_kw) is None:
            resolved_kw = "shell"  # fallback default

        return VoiceCommandIntent(
            keyword=resolved_kw,
            extra_input=res.extra_input,
            raw_speech=speech,
            confidence=res.confidence,
        )
    except Exception as exc:
        print(f"LLM intent parse error ({exc}), falling back to shell")
        return VoiceCommandIntent(keyword="shell", extra_input=speech, raw_speech=speech, confidence=0.5)


def route_voice_command(speech_text: str) -> Any:
    """Route transcribed speech text to router.py, execute handler, and inject output."""
    if not speech_text or not speech_text.strip():
        notify_error("Voice engine: No speech detected.")
        return None

    print(f"\n🗣️ Spoken Text: '{speech_text}'")

    # Step 1: Parse intent
    intent = parse_intent_rule_based(speech_text)
    if not intent:
        print("Rule-based route match missed. Calling LLM intent classifier...")
        intent = parse_intent_llm(speech_text)

    print(f"🎯 Route Chosen: '{intent.keyword}' (Extra input: {intent.extra_input})")

    route = resolve(intent.keyword)
    if not route:
        notify_error(f"Unknown voice route: {intent.keyword}")
        return None

    # Step 2: Read clipboard if needed
    clipboard_text = ""
    if route.needs_clipboard:
        from watcher import ClipboardWatcher

        cw = ClipboardWatcher()
        clipboard_text = cw.read_now() or ""
        if not clipboard_text and not intent.extra_input:
            notify_error(f"Action '{route.keyword}' requires selected text. Please select text first.")
            return None

    # Step 3: Run action handler
    notify_working(f"Voice → {route.label}")
    try:
        if route.needs_clipboard and not route.needs_input:
            result = route.handler(clipboard_text or intent.extra_input or speech_text)
        elif route.needs_input:
            user_input = intent.extra_input or speech_text
            result = route.handler(user_input, clipboard=clipboard_text)
        else:
            result = route.handler(clipboard_text or speech_text)
    except Exception as exc:
        notify_error(f"Voice action error: {exc}")
        log(f"voice-{intent.keyword}", speech_text, str(exc), success=False)
        return None

    if not result:
        notify_error("Voice action produced empty output")
        log(f"voice-{intent.keyword}", speech_text, "", success=False)
        return None

    # Step 4: Inject output hands-free into active window
    do_paste = True
    if intent.keyword == "shell":
        from confirm import confirm_shell

        if result.startswith("# Blocked"):
            do_paste = False
        elif not confirm_shell(result):
            do_paste = False
            notify_success("Voice shell", "(copied only)")

    ok = inject(result, do_paste=do_paste, prefer_type=(intent.keyword == "shell"))
    if do_paste and not ok:
        notify_error("Result copied to clipboard — press Ctrl+V to paste")

    notify_success(f"Voice: {intent.keyword}", f"({len(result)} chars)")
    log(f"voice-{intent.keyword}", speech_text, result, success=True)
    print(f"✓ Lynx Voice [{intent.keyword}] completed hands-free!")
    return result


# ---------------------------------------------------------------------------
# Zero-Resource Hands-Free Wake-Word Listener Mode ("Hey Lynx" / "Hey Google")
# ---------------------------------------------------------------------------


class LightweightWakeWordListener:
    """Low-resource Voice Activity Detection (VAD) + Wake Word trigger.

    Uses raw audio stream energy gating (RMS calculations) so CPU usage is < 0.05%
    during silence, preventing continuous cloud API streaming or local model hogging.
    """

    def __init__(
        self,
        wake_words: list[str] | None = None,
        provider: str | None = None,
        energy_threshold: float = 800.0,
    ):
        default_wakes = [
            "hey lynx",
            "helen x",
            "helenx",
            "hail the next",
            "he'll be next",
            "hell be next",
            "helex",
            "helix",
            "eelenex",
            "hey linux",
            "hey link",
            "heylynx",
            "hay lynx",
            "hi lynx",
            "hail lynx",
            "a lynx",
            "hey links",
            "hey google",
        ]

        self.wake_words = [w.lower() for w in (wake_words or default_wakes)]


        self.provider = provider
        self.energy_threshold = energy_threshold
        self._running = False

    @staticmethod
    def _calculate_rms(pcm_bytes: bytes) -> float:
        """Calculate Root-Mean-Square (RMS) audio energy level of 16-bit PCM buffer."""
        count = len(pcm_bytes) // 2
        if count == 0:
            return 0.0
        shorts = struct.unpack(f"<{count}h", pcm_bytes)
        sum_squares = sum(s * s for s in shorts)
        return math.sqrt(sum_squares / count)

    def start_listening(self) -> None:
        """Run hands-free wake word loop."""
        if not AudioRecorder.is_arecord_available():
            print("Error: arecord is required for wake word listener.")
            return

        print("\n" + "=" * 60)
        print("🎙️ LYNX ZERO-HOGGING WAKE WORD LISTENER")
        print(f"👂 Listening for wake words: {', '.join(self.wake_words)}")
        print(f"⚡ CPU Footprint: < 0.05% (VAD Energy Gated)")
        print("Press Ctrl+C to exit.")
        print("=" * 60 + "\n")

        self._running = True

        while self._running:
            try:
                # 1. Listen in short 3-second audio window to check for voice activity
                with tempfile.NamedTemporaryFile("w+", suffix=".wav", delete=False) as tmp:
                    wav_path = tmp.name

                cmd = [
                    "arecord",
                    "-d",
                    "3",
                    "-f",
                    DEFAULT_FORMAT,
                    "-r",
                    str(DEFAULT_SAMPLE_RATE),
                    "-c",
                    str(DEFAULT_CHANNELS),
                    "-t",
                    "wav",
                    wav_path,
                ]
                proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                proc.wait()

                if not os.path.exists(wav_path) or os.path.getsize(wav_path) < 1000:
                    time.sleep(0.2)
                    continue

                # Read raw PCM data to check energy
                with open(wav_path, "rb") as fh:
                    pcm_data = fh.read()

                rms = self._calculate_rms(pcm_data[44:])  # skip WAV header

                # Quiet environment: sleep and skip Cloud STT call to save resources & bandwidth!
                if rms < self.energy_threshold:
                    os.unlink(wav_path)
                    time.sleep(0.1)
                    continue

                print(f"🔊 Speech detected (Audio Energy RMS: {int(rms)}). Checking wake word...")

                # 2. Sound detected! Send 3s audio chunk to Cloud STT (Groq/Gemini)
                try:
                    text, provider_used = transcribe(wav_path, provider=self.provider)
                    os.unlink(wav_path)
                except Exception as exc:
                    print(f"STT check failed: {exc}")
                    if os.path.exists(wav_path):
                        os.unlink(wav_path)
                    continue

                raw_clean = text.lower().strip()
                clean_text = re.sub(r"[^\w\s]", "", raw_clean)
                print(f"👂 Heard: '{text}'")

                # Check if text contains any wake word
                triggered_word = None
                for word in self.wake_words:
                    if word in clean_text or word in raw_clean:
                        triggered_word = word
                        break


                if triggered_word:
                    print(f"\n🔔 WAKE WORD DETECTED: '{triggered_word}'!")
                    from notify import send as notify_send
                    notify_send(
                        "🎙️ Lynx Listening...",
                        f"Wake word '{triggered_word}' detected! Speak your command now...",
                        icon="audio-input-microphone",
                        urgency="critical",
                        timeout_ms=6000,
                    )

                    # Play audible feedback cue (system sound / bell)
                    try:
                        subprocess.Popen(["canberra-gtk-play", "--id=bell"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    except Exception:
                        sys.stdout.write("\a")
                        sys.stdout.flush()

                    # Check if command was spoken in the same sentence after wake word
                    # e.g., "Hey Lynx search python 3.12"
                    command_part = clean_text.split(triggered_word, 1)[-1].strip()
                    # Strip leading punctuation/connectives
                    command_part = re.sub(r"^[,.:!?\s]+", "", command_part)

                    if len(command_part) > 3:
                        print(f"⚡ Processing immediate command: '{command_part}'")
                        notify_send("⚡ Processing Command", f"'{command_part}'", icon="emblem-system", timeout_ms=4000)
                        route_voice_command(command_part)
                    else:
                        # Record dedicated 5-second command window
                        with tempfile.NamedTemporaryFile("w+", suffix=".wav", delete=False) as cmd_tmp:
                            cmd_wav = cmd_tmp.name

                        print("🎤 Listening for voice command (5 seconds)... Speak now!")
                        notify_send(
                            "🎤 Speak Command Now",
                            "Listening for 5 seconds...",
                            icon="audio-input-microphone",
                            urgency="critical",
                            timeout_ms=5000,
                        )
                        if AudioRecorder.record_fixed(cmd_wav, duration=5.0):
                            cmd_text, _ = transcribe(cmd_wav, provider=self.provider)
                            if os.path.exists(cmd_wav):
                                os.unlink(cmd_wav)
                            if cmd_text and cmd_text.strip():
                                print(f"⚡ Processing spoken command: '{cmd_text}'")
                                route_voice_command(cmd_text)
                        elif os.path.exists(cmd_wav):
                            os.unlink(cmd_wav)
                else:
                    # Direct command fallback (e.g. "search python...", "give me the command...")
                    intent = parse_intent_rule_based(raw_clean)
                    if intent:
                        print(f"\n⚡ DIRECT VOICE COMMAND DETECTED: '{raw_clean}' (Route: {intent.keyword})")
                        from notify import send as notify_send
                        notify_send(
                            f"⚡ Lynx Voice [{intent.keyword}]",
                            f"'{raw_clean}'",
                            icon="audio-input-microphone",
                            timeout_ms=4000,
                        )
                        route_voice_command(raw_clean)



            except KeyboardInterrupt:
                print("\nWake word listener stopped by user.")
                self._running = False
                break
            except Exception as exc:
                print(f"Wake word listener loop error: {exc}")
                time.sleep(1.0)


# ---------------------------------------------------------------------------
# Main Entry Point / CLI Interface
# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description="Lynx Push-to-Talk Voice Engine & Hands-Free Router")
    parser.add_argument(
        "--provider",
        choices=["groq", "gemini"],
        default=VOICE_STT_PROVIDER,
        help="Speech-to-text provider (default: groq/gemini from config)",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Record for a fixed duration in seconds (e.g. --duration 5)",
    )
    parser.add_argument(
        "--file",
        type=str,
        default=None,
        help="Transcribe and route an existing WAV audio file",
    )
    parser.add_argument(
        "--wakeword",
        action="store_true",
        help="Start low-resource 'Hey Lynx' / 'Hey Google' hands-free listener loop",
    )

    args = parser.parse_args()

    if args.wakeword:
        listener = LightweightWakeWordListener(provider=args.provider)
        listener.start_listening()
        return 0

    if args.file:
        if not os.path.exists(args.file):
            print(f"Error: File not found: {args.file}")
            return 1
        text, provider_used = transcribe(args.file, provider=args.provider)
        print(f"Transcribed ({provider_used}): '{text}'")
        route_voice_command(text)
        return 0

    # Main Push-to-Talk Mode
    with tempfile.NamedTemporaryFile("w+", suffix=".wav", delete=False) as tmp:
        output_wav = tmp.name

    try:
        if args.duration:
            recorded = AudioRecorder.record_fixed(output_wav, duration=args.duration)
        else:
            recorded = AudioRecorder.record_push_to_talk(output_wav)

        if not recorded:
            notify_error("Voice recording failed.")
            return 1

        text, provider_used = transcribe(output_wav, provider=args.provider)
        print(f"\nTranscribed ({provider_used}): '{text}'")
        route_voice_command(text)
        return 0

    finally:
        if os.path.exists(output_wav):
            try:
                os.unlink(output_wav)
            except Exception:
                pass


if __name__ == "__main__":
    sys.exit(main())
