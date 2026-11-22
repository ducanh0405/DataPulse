"""Speech: the two outside calls are replaced by fakes, so no network and no key are needed."""

import asyncio

import pytest

from app import speech
from app.share import settings


class FakeCommunicator:
    def __init__(self, text, voice, fail=False):
        self.text, self.voice, self.fail = text, voice, fail

    async def stream(self):
        yield {"type": "audio", "data": b"ab"}
        yield {"type": "WordBoundary", "offset": 1}  # not audio: must be left out
        if self.fail:
            raise RuntimeError("no connection")
        yield {"type": "audio", "data": b"cd"}


def use_key(monkeypatch, value="fake-key"):
    key_for = {"GEMINI_API_KEY": value}
    monkeypatch.setattr(settings, "secret", key_for.get)


def test_transcribe_returns_the_text_the_model_heard(monkeypatch):
    use_key(monkeypatch)
    seen = {}

    def fake(audio, mime_type, lang, key):
        seen.update(audio=audio, mime_type=mime_type, lang=lang, key=key)
        return "  Doanh số miền Tây tuần này thế nào \n"

    monkeypatch.setattr(speech, "_gemini_transcript", fake)
    result = speech.transcribe(b"RIFF", "audio/webm", "vi")
    assert result == {"text": "Doanh số miền Tây tuần này thế nào", "duration_ms": None}
    assert seen == {"audio": b"RIFF", "mime_type": "audio/webm", "lang": "vi", "key": "fake-key"}


def test_transcribe_without_a_key_is_unavailable(monkeypatch):
    use_key(monkeypatch, None)
    monkeypatch.setattr(speech, "_gemini_transcript", lambda *a: pytest.fail("called without key"))
    with pytest.raises(speech.SpeechUnavailable, match="GEMINI_API_KEY"):
        speech.transcribe(b"x", "audio/webm")


def test_transcribe_turns_a_service_error_into_unavailable(monkeypatch):
    use_key(monkeypatch)

    def boom(*args):
        raise RuntimeError("503 UNAVAILABLE")

    monkeypatch.setattr(speech, "_gemini_transcript", boom)
    with pytest.raises(speech.SpeechUnavailable, match="503"):
        speech.transcribe(b"x", "audio/webm")


@pytest.mark.parametrize(
    ("lang", "voice"),
    [("vi", "vi-VN-HoaiMyNeural"), ("en", "en-US-AriaNeural"), ("fr", "vi-VN-HoaiMyNeural")],
)
def test_synthesize_picks_the_voice_for_the_language(monkeypatch, lang, voice):
    made = []

    def communicator(text, voice):
        made.append((text, voice))
        return FakeCommunicator(text, voice)

    monkeypatch.setattr(speech, "_communicator", communicator)
    audio = asyncio.run(speech.synthesize("Xin chào", lang))
    assert audio == b"abcd"
    assert made == [("Xin chào", voice)]


def test_synthesize_turns_a_service_error_into_unavailable(monkeypatch):
    monkeypatch.setattr(speech, "_communicator", lambda t, v: FakeCommunicator(t, v, fail=True))
    with pytest.raises(speech.SpeechUnavailable, match="no connection"):
        asyncio.run(speech.synthesize("Xin chào", "vi"))


def test_synthesize_with_no_audio_is_unavailable(monkeypatch):
    class Silent(FakeCommunicator):
        async def stream(self):
            yield {"type": "WordBoundary"}

    monkeypatch.setattr(speech, "_communicator", lambda t, v: Silent(t, v))
    with pytest.raises(speech.SpeechUnavailable):
        asyncio.run(speech.synthesize("Xin chào", "vi"))
