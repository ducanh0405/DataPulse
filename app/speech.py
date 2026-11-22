"""Speech to text and text to speech: the only module that calls a speech service, so the
provider is a one-file swap (demo: Gemini and edge-tts; pilot: Azure AI Speech).

Neither function produces a number a user sees: the text spoken is text the system already
produced, and the transcript is only handed to the question pipeline.
"""

from __future__ import annotations

from app.share import settings

VOICES = {"vi": "vi-VN-HoaiMyNeural", "en": "en-US-AriaNeural"}
DEFAULT_VOICE = VOICES["vi"]

TRANSCRIBE_PROMPT = (
    "Transcribe this audio verbatim, in the language spoken. "
    "Reply with the transcript only: no quotes, no notes, no translation."
)


class SpeechUnavailable(Exception):  # noqa: N818 - the service is down, not a bug
    """No key, no network, or an error from the speech service."""


def transcribe(audio: bytes, mime_type: str, lang: str | None = None) -> dict:
    """Audio to text. `duration_ms` is None: Gemini does not report it."""
    key = settings.secret("GEMINI_API_KEY")
    if not key:
        raise SpeechUnavailable("GEMINI_API_KEY is not set (see .env.example)")
    try:
        text = _gemini_transcript(audio, mime_type, lang, key)
    except Exception as e:  # noqa: BLE001 - any failure means "no transcript"
        raise SpeechUnavailable(f"{type(e).__name__}: {e}") from e
    return {"text": text.strip(), "duration_ms": None}


def _gemini_transcript(audio: bytes, mime_type: str, lang: str | None, key: str) -> str:
    from google import genai  # imported here so the rest of the app runs without it
    from google.genai import types

    cfg = settings.config()["llm"]
    client = genai.Client(
        api_key=key,
        http_options=types.HttpOptions(timeout=int(cfg["timeout_seconds"] * 1000)),
    )
    prompt = TRANSCRIBE_PROMPT + (f" The language is probably {lang}." if lang else "")
    response = client.models.generate_content(
        model=cfg["model"],
        contents=[prompt, types.Part.from_bytes(data=audio, mime_type=mime_type)],
        config=types.GenerateContentConfig(temperature=0.0),
    )
    return response.text or ""


# shortcut: edge-tts calls the speech service of the Edge browser, which is not an official
# API; fine for the demo, upgrade to Azure AI Speech (TTS) for the pilot.
async def synthesize(text: str, lang: str) -> bytes:
    """Text to MP3 bytes (audio/mpeg). An unknown language gets the Vietnamese voice."""
    voice = VOICES.get(lang, DEFAULT_VOICE)
    try:
        stream = _communicator(text, voice).stream()
        chunks = [c["data"] async for c in stream if c["type"] == "audio"]
    except Exception as e:  # noqa: BLE001 - any failure means "no audio"
        raise SpeechUnavailable(f"{type(e).__name__}: {e}") from e
    if not chunks:
        raise SpeechUnavailable("the speech service returned no audio")
    return b"".join(chunks)


def _communicator(text: str, voice: str):
    import edge_tts

    return edge_tts.Communicate(text, voice)
