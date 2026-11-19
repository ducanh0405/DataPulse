"""Speech in and out (voice): the only module that calls a speech service, so the pilot swaps
it for Azure AI Speech in one file.

Voice is a thin layer around Ask (chained, decision D4): a recording becomes text, the text
goes to Ask like a typed question, and the answer's spoken text (app/share/spoken.py) is read
aloud. Nothing here computes or changes a number.

- Speech to text: the language model writes the words down (`llm.transcribe`), after a check
  that the recording is long and loud enough to hold speech, so silence never becomes a
  made-up question.
- Text to speech: edge-tts in the demo (not an official API), in the voice of the answer's
  language. It reads only text the system wrote to the audit log (`audio_for`), never free
  text sent by a client.
"""

from __future__ import annotations

import array
import hashlib
import io
import math
import wave
from collections.abc import Callable
from functools import cache
from pathlib import Path

from app.share import audit, llm, settings
from app.share.tools import metric_list


class SpeechUnavailable(Exception):  # noqa: N818 - the service is down, not a bug
    """The speech or language service did not answer."""


class NoSpeech(Exception):  # noqa: N818 - a log record without spoken text
    """No spoken text for that log id."""


def _cfg() -> dict:
    return settings.config()["speech"]


def voice(lang: str) -> str:
    return _cfg()["voice_en" if lang == "en" else "voice_vi"]


# -- speech to text ---------------------------------------------------------------------


def transcribe(
    audio: bytes,
    mime_type: str,
    write_down: Callable[[bytes, str, list[str]], str] | None = None,
) -> dict:
    """{"text": the words said ("" when none), "duration_ms": length of a WAV recording,
    "contrast": its speech contrast, kept so the threshold can be checked on real
    microphones}. `write_down` replaces the model in tests."""
    duration_ms = contrast = None
    if mime_type in ("audio/wav", "audio/x-wav", "audio/wave"):
        duration_ms, loud, contrast = _wav_level(audio)
        cfg = _cfg()
        quiet = loud < cfg["silence_rms"] or contrast < cfg["speech_contrast"]
        contrast = round(contrast, 1)
        if duration_ms < cfg["min_seconds"] * 1000 or quiet:
            return {"text": "", "duration_ms": duration_ms, "contrast": contrast}
        if duration_ms > cfg["max_seconds"] * 1000:
            raise ValueError(f"recording longer than {cfg['max_seconds']} s")
    elif not audio:
        return {"text": "", "duration_ms": 0, "contrast": None}
    write_down = write_down or llm.transcribe
    try:
        text = write_down(audio, mime_type, vocabulary())
    except llm.LLMUnavailable as e:
        raise SpeechUnavailable(str(e)) from e
    return {"text": " ".join(text.split()), "duration_ms": duration_ms, "contrast": contrast}


def _wav_level(audio: bytes) -> tuple[int, int, float]:
    """Length in ms, loudness (RMS) and speech contrast of a 16-bit WAV recording: the
    loudness of its loud 30 ms frames (90th percentile) over its quiet ones (20th)."""
    try:
        with wave.open(io.BytesIO(audio)) as w:
            raw = w.readframes(w.getnframes())
            rate, width = w.getframerate(), w.getsampwidth()
            ms = int(w.getnframes() / rate * 1000)
    except (wave.Error, EOFError) as e:
        raise ValueError(f"not a WAV recording: {e}") from e
    if not raw:
        return ms, 0, 0.0
    if width != 2:  # the page records 16-bit PCM; anything else is not ours to judge
        raise ValueError("expected 16-bit PCM WAV")
    samples = array.array("h", raw)
    rms = int(math.sqrt(sum(s * s for s in samples) / len(samples)))
    step = max(1, rate * 30 // 1000)
    frames = sorted(
        math.sqrt(sum(s * s for s in samples[i : i + step]) / step)
        for i in range(0, len(samples) - step + 1, step)
    )
    if len(frames) < 5:
        return ms, rms, 0.0
    floor = max(frames[len(frames) // 5], 1.0)
    return ms, rms, frames[int(len(frames) * 0.9)] / floor


@cache
def vocabulary() -> list[str]:
    """Words the transcript should spell our way: the brand and the trade acronyms. Not the
    metric and product names: given those, the model "corrected" a spoken "hộp 180" into the
    label "RTD carton 180 ml" (live test, 19/11/2026); Ask reads the words as they are said."""
    channels = metric_list()["dimensions"]["channel"]["members"]
    return ["Milo", *channels, "eCom", "NPP", "SKU", "ROS", "YoY", "MTD", "YTD", "RTD"]


# -- text to speech ---------------------------------------------------------------------


# edge-tts often returns no audio for the first request after a pause, and answers a few
# seconds later (seen 19/11/2026). For the demo, make the answers' audio ahead of time.
TTS_RETRY_WAIT_SECONDS = (2, 4, 6)


async def synthesize(text: str, lang: str) -> bytes:
    """MP3 of `text` read in the voice of `lang`."""
    import asyncio

    import edge_tts

    for wait in (*TTS_RETRY_WAIT_SECONDS, None):
        try:
            out = bytearray()
            async for chunk in edge_tts.Communicate(text, voice(lang)).stream():
                if chunk["type"] == "audio":
                    out += chunk["data"]
            if out:
                return bytes(out)
            raise SpeechUnavailable("the speech service returned no audio")
        except Exception as e:  # noqa: BLE001 - any failure means "no audio"
            if wait is None:
                raise SpeechUnavailable(f"{type(e).__name__}: {e}") from e
            await asyncio.sleep(wait)
    raise AssertionError("unreachable")


def spoken_text(log_id: str, log_dir: Path = audit.LOG_DIR) -> tuple[str, str]:
    """(text, lang) the system logged to be read aloud for `log_id`."""
    for record in reversed(audit.read(log_dir)):
        if record.get("log_id") == log_id:
            text = (record.get("result") or {}).get("speech")
            if not text:
                break
            return text, (record.get("params") or {}).get("lang") or "vi"
    raise NoSpeech(log_id)


async def audio_for(
    log_id: str,
    log_dir: Path = audit.LOG_DIR,
    speak: Callable | None = None,
) -> bytes:
    """MP3 of the logged spoken text of `log_id`. Kept in logs/speech/ by voice and text, so
    a rehearsal of the demo questions makes their audio ahead of time and the same answer is
    never sent to the speech service twice. `speak` replaces the service in tests."""
    text, lang = spoken_text(log_id, log_dir)
    key = hashlib.sha256(f"{voice(lang)}\n{text}".encode()).hexdigest()[:24]
    path = log_dir / "speech" / f"{key}.mp3"
    if path.exists():
        return path.read_bytes()
    audio = await (speak or synthesize)(text, lang)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(audio)
    return audio
