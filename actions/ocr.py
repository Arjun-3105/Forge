"""OCR action — extract code and terminal text from PNG images on the clipboard.

Flow: read PNG bytes from the Wayland clipboard (`wl-paste -t image/png`, with
an X11 `xclip` fallback) → send to Gemini Vision for faithful text extraction →
store the extracted text back on the clipboard (`wl-copy`, `xclip` fallback) →
return it so the daemon can also paste it into the focused window.

Requires ``GEMINI_API_KEY`` in `.env`. The model is configurable via the
``LYNX_OCR_MODEL`` env var (defaults to ``gemini-2.5-flash``).
"""

from __future__ import annotations

import io
import os
import subprocess

from config import GEMINI_API_KEY

READ_TIMEOUT = 5
COPY_TIMEOUT = 5
# Gemini image input is capped around 20MB.
MAX_IMAGE_BYTES = 20 * 1024 * 1024
# Downscale anything above ~4M pixels (e.g. 4K captures); a 1920x1080
# screenshot stays untouched for crisp OCR.
MAX_OCR_PIXELS = 4_194_304

DEFAULT_MODEL = "gemini-2.5-flash"


PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
FALLBACK_MODELS = ["gemini-2.5-flash", "gemini-flash-latest", "gemini-2.5-flash-lite"]

OCR_PROMPT = (
    "You are a precise OCR engine. Reproduce ALL visible text in this image "
    "exactly as written — do not summarize, translate, or rewrite anything.\n"
    "Rules:\n"
    "- Preserve indentation, spacing, and line breaks exactly.\n"
    "- For code: output the code verbatim, no commentary.\n"
    "- For terminals: include every command and its output. Do NOT include "
    "shell prompt symbols (such as $, #, >, or ❯) at the start of lines.\n"
    "- Output ONLY the raw extracted text — no markdown code fences, no "
    "quotes, no headers, no explanations."
)


def read_clipboard_png() -> bytes:
    """Read PNG bytes from the Wayland clipboard, or raise a clear error."""
    attempts = [
        # Wayland (primary target)
        ["wl-paste", "-t", "image/png"],
        # X11 fallback for environments without a Wayland compositor
        ["xclip", "-selection", "clipboard", "-t", "image/png", "-o"],
    ]
    for cmd in attempts:
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=READ_TIMEOUT)
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
            continue
        if proc.returncode == 0 and proc.stdout and proc.stdout.startswith(PNG_MAGIC):
            return proc.stdout
    raise ValueError(
        "Clipboard does not contain a PNG image — copy a screenshot first "
        "(e.g. Shift+PrintScreen, or Ctrl+C on an image)"
    )


def _maybe_downscale(png: bytes) -> bytes:
    """Best-effort downscale so very large screenshots stay under API limits."""
    if len(png) > MAX_IMAGE_BYTES:
        try:
            from PIL import Image
        except ImportError:
            return png
    else:
        try:
            from PIL import Image
        except ImportError:
            return png

    try:
        img = Image.open(io.BytesIO(png))
        w, h = img.size
        if w * h <= MAX_OCR_PIXELS:
            return png
        scale = (MAX_OCR_PIXELS / (w * h)) ** 0.5
        img = img.resize(
            (max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS
        )
        out = io.BytesIO()
        img.save(out, format="PNG")
        return out.getvalue()
    except Exception:
        return png


def extract_text(png: bytes, model: str | None = None) -> str:
    """Run Gemini Vision on PNG bytes and return the extracted text verbatim."""
    if not GEMINI_API_KEY:
        raise ValueError(
            "GEMINI_API_KEY is not set — add it to .env "
            "(free key: https://aistudio.google.com/apikey)"
        )

    from google import genai

    client = genai.Client(api_key=GEMINI_API_KEY)
    models_to_try = [model] if model else FALLBACK_MODELS
    last_err = None

    for m in models_to_try:
        try:
            response = client.models.generate_content(
                model=m,
                contents=[
                    genai.types.Part.from_bytes(
                        data=_maybe_downscale(png), mime_type="image/png"
                    ),
                    OCR_PROMPT,
                ],
            )
            text = clean_markdown_fences(response.text or "")
            if text:
                return text
        except Exception as exc:
            last_err = exc
            continue

    if last_err:
        raise ValueError(f"Gemini OCR error: {last_err}")
    raise ValueError("Gemini returned no text — is the image empty?")


def clean_markdown_fences(text: str) -> str:
    """Drop an accidental ```-wrapped response (OCR output must be raw text)."""
    text = text.strip()
    if not text.startswith("```"):
        return text
    lines = text.splitlines()[1:]
    if lines and lines[-1].strip().startswith("```"):
        lines = lines[:-1]
    return "\n".join(lines).strip()


def copy_to_clipboard(text: str) -> bool:
    """Store text on the clipboard (wl-copy, xclip fallback)."""
    try:
        proc = subprocess.Popen(
            ["wl-copy", "--trim-newline"],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        proc.communicate(input=text, timeout=COPY_TIMEOUT)
        if proc.returncode == 0:
            return True
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        pass

    try:
        proc = subprocess.run(
            ["xclip", "-selection", "clipboard"],
            input=text,
            text=True,
            capture_output=True,
            timeout=COPY_TIMEOUT,
        )
        return proc.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as exc:
        print(f"clipboard copy failed: {exc}")
        return False


def run(text: str = "") -> str:
    """Handler entry point: clipboard PNG → Gemini OCR → text stored on clipboard.

    ``text`` is unused — OCR reads the image from the clipboard itself, which
    is why this route must not require a text clipboard.
    """
    png = read_clipboard_png()
    extracted = extract_text(png)
    if not copy_to_clipboard(extracted):
        raise ValueError("OCR succeeded but writing the text to clipboard failed")
    return extracted