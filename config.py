"""Shared configuration and LLM client setup."""

import os
from typing import Any

from dotenv import load_dotenv

load_dotenv()

MODEL_PROVIDER = os.getenv("MODEL_PROVIDER", "groq").lower()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
VOICE_STT_PROVIDER = os.getenv("VOICE_STT_PROVIDER", "groq").lower()

SOCKET_PATH = os.getenv("LYNX_SOCKET", "/tmp/lynx.sock")
HOTKEY = os.getenv("LYNX_HOTKEY", "<Super><Shift>t")
VOICE_HOTKEY = os.getenv("LYNX_VOICE_HOTKEY", "<Super><Shift>v")
MODEL = os.getenv("LYNX_MODEL", "llama-3.3-70b-versatile")
STATE_TIMEOUT = int(os.getenv("LYNX_STATE_TIMEOUT", "5"))


def create_llm_client() -> dict[str, Any]:
    """Create instructor-wrapped LLM client (Groq default, Gemini fallback)."""
    import instructor

    if MODEL_PROVIDER == "gemini" and GEMINI_API_KEY:
        try:
            client = instructor.from_provider(
                "google/gemini-2.5-flash-lite",
                api_key=GEMINI_API_KEY,
            )
            return {
                "client": client,
                "raw_client": client,
                "model": "google/gemini-2.5-flash-lite",
                "provider": "gemini",
            }
        except Exception as exc:
            print(f"Gemini init failed ({exc}), falling back to Groq")

    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is required (set in .env)")

    from groq import Groq

    groq = Groq(api_key=GROQ_API_KEY)
    client = instructor.from_groq(groq)
    return {
        "client": client,
        "raw_client": groq,
        "model": "llama-3.3-70b-versatile",
        "provider": "groq",
    }

