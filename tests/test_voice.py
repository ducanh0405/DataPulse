"""Voice: the spoken text (app/share/spoken.py), speech in and out (app/share/speech.py) and
the API routes (app/api.py). Normal runs never call the network: the model's transcript and
the speech service are fakes. The round trips with real edge-tts and Gemini run only with
DATAPULSE_LIVE_VOICE=1 (they cost model requests)."""

from __future__ import annotations

import asyncio
import io
import math
import os
import re
import struct
import wave

import pytest

from app.share import speech, spoken, wording
from tests.test_tools import RAW, ROOT
from tests.test_understand import blank

needs_data = pytest.mark.skipif(
    not (RAW / "sales_daily.csv").exists(), reason="data/raw not generated"
)
live = pytest.mark.skipif(
    os.environ.get("DATAPULSE_LIVE_VOICE") != "1", reason="live voice: set DATAPULSE_LIVE_VOICE=1"
)


def wav(seconds: float, amplitude: int, rate: int = 16000, bursts: bool = True) -> bytes:
    """A 16-bit mono WAV: a 440 Hz tone of `amplitude` (0 is silence), in bursts like
    syllables (200 ms on, 100 ms quiet), or steady with `bursts=False`."""
    n = int(seconds * rate)

    def level(i):
        return amplitude if not bursts or (i * 1000 // rate) % 300 < 200 else amplitude // 50

    frames = b"".join(
        struct.pack("<h", int(level(i) * math.sin(2 * math.pi * 440 * i / rate))) for i in range(n)
    )
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(frames)
    return out.getvalue()


# -- the spoken text --------------------------------------------------------------------


@pytest.fixture(scope="module")
def bot(tmp_path_factory):
    from app.ask.assistant import Assistant

    return Assistant(log_dir=tmp_path_factory.mktemp("logs"))


MEKONG, HCMC = {"region": "Mekong"}, {"region": "HCMC"}
HCMC_TT_180 = {"region": "HCMC", "channel": "TT", "sku": "RTD-180"}
HANOI_OOH_CAN = {"region": "Hanoi", "channel": "OOH", "sku": "RTD-CAN240"}
ANSWERS = [  # (question, the form the model should fill)
    ("doanh số miền tây tuần rồi so cùng kỳ",
     dict(metric="sales", period="last_week", compare="yoy", filters=MEKONG)),
    ("doanh số HCMC tuần trước", dict(metric="sales", period="last_week", filters=HCMC)),
    ("tỷ lệ có hàng hộp 180 TT HCM tuần trước",
     dict(metric="numeric_distribution", period="last_week", filters=HCMC_TT_180)),
    ("doanh số tháng 10 theo vùng",
     dict(metric="sales", period="2026-10", by="region", compare="previous")),
    ("giá cổ phiếu Nestlé hôm nay", dict(kind="refuse", refusal="outside_project")),
    ("so ngay ton kho gio bao nhieu", dict(metric="days_of_cover", period="yesterday")),
    ("tháng này có khuyến mãi gì", dict(kind="document")),
    ("What were sales in the Mekong Delta last week vs last year?",
     dict(metric="sales", period="last_week", compare="yoy", filters=MEKONG)),
    ("Ha Noi OOH can 240 numeric distribution last week",
     dict(metric="numeric_distribution", period="last_week", filters=HANOI_OOH_CAN)),
]  # fmt: skip


def answer(bot, question, form):
    from app.ask.assistant import Form

    return bot.ask(question, form=Form(**form))


def numbers(text: str) -> set[str]:
    """Every number, without its thousands or decimal signs ("1.042" and "1,042" -> "1042")."""
    return {re.sub(r"[.,]", "", n) for n in re.findall(r"\d[\d.,]*\d|\d", text)}


@needs_data
@pytest.mark.parametrize(("question", "form"), ANSWERS, ids=[q[:30] for q, _ in ANSWERS])
def test_the_spoken_text_is_short_and_speakable(bot, question, form):
    a = answer(bot, question, form)
    said = a["speech"]["text"]
    assert said and len(said) < 400
    assert not re.search(r"\d/\d", said)  # dates said as words, not 09/11
    assert "%" not in said and "|" not in said and "\n" not in said and "`" not in said
    assert "NPP-" not in said  # codes said as words
    for note in a.get("notes") or []:
        assert note not in said  # notes stay on screen, one pointer instead
    # The voice adds no number the screen does not show (long ones only rounded).
    assert numbers(said) <= numbers(a["text"]) | numbers(_rounded(a["text"]))


def _rounded(text: str) -> str:
    """The text with numbers of 3 digits or more before the decimal sign rounded, as said."""
    vi = re.sub(
        r"(\d[\d.]*),(\d+)", lambda m: str(round(float(m[1].replace(".", "") + "." + m[2]))), text
    )
    return re.sub(
        r"(\d[\d,]*)\.(\d+)", lambda m: str(round(float(m[1].replace(",", "") + "." + m[2]))), vi
    )  # noqa: E501


@needs_data
def test_a_data_note_is_pointed_to_not_read(bot):
    a = answer(bot, *ANSWERS[1])
    assert a["notes"] and a["speech"]["text"].endswith("Có ghi chú về dữ liệu trên màn hình.")


@needs_data
def test_the_spoken_text_is_in_the_language_of_the_answer(bot):
    a = answer(bot, *ANSWERS[7])
    assert a["lang"] == "en"
    said = a["speech"]["text"]
    assert "week 46 of 2026" in said and "percent" in said and "billion dong" in said
    assert "compared with" in said and " vs " not in said


def test_long_numbers_are_rounded_not_cut_and_dates_said_as_words():
    with wording.use("vi"):
        text = (
            "Doanh số, Tháng 10/2026 (01/10–31/10/2026): 1.062,03 tỷ đồng. "
            "Tăng 1,9% so với kỳ trước (1.041,73 tỷ đồng)."
        )
        said = spoken.aloud({"text": text})
    assert said == (
        "Doanh số, tháng 10 năm 2026: 1.062 tỷ đồng. "
        "Tăng 1,9 phần trăm so với kỳ trước (1.042 tỷ đồng)."
    )
    with wording.use("en"):
        text = (
            "Data from NPP-HCMC-01 is incomplete on 14–15 Nov 2026, so it is read on 13 Nov 2026."
        )
        said = spoken.aloud({"text": text})
    assert said == (
        "Data from distributor HCMC 01 is incomplete on 14 to 15 November 2026, so it is read "
        "on 13 November 2026."
    )


def test_the_english_voice_never_reads_vietnamese():
    # The company documents are Vietnamese only (plan-english E5): an English answer names or
    # quotes them, and the English voice would read Vietnamese words.
    with wording.use("en"):
        said = spoken.aloud(
            {"text": "I could not find this in the company documents I have. The documents I "
                     "have: Định nghĩa chỉ số, Lịch khuyến mãi Milo 2026."}
        )  # fmt: skip
    assert said == (
        "I could not find this in the company documents I have. "
        "Part of this answer is in Vietnamese; it is on screen."
    )


def test_at_most_three_sentences_and_no_table():
    with wording.use("vi"):
        said = spoken.aloud({"text": "Một. Hai. Ba. Bốn.\n| a | b |\n|---|---|"})
    assert said == "Một. Hai. Ba."


# -- speech in --------------------------------------------------------------------------


def test_silence_or_a_click_is_no_question_and_never_reaches_the_model():
    def model(*_):
        raise AssertionError("the model must not be asked")

    assert speech.transcribe(wav(2, 0), "audio/wav", model)["text"] == ""  # silence
    assert speech.transcribe(wav(0.1, 8000), "audio/wav", model)["text"] == ""  # a click
    # a steady tone or hum: loud, but flat. The model wrote a made-up question for one
    # (live, 19/11/2026), so it never gets one.
    assert speech.transcribe(wav(2, 8000, bursts=False), "audio/wav", model)["text"] == ""


def test_a_recording_with_sound_is_written_down_with_its_length():
    got = speech.transcribe(wav(1.5, 8000), "audio/wav", lambda *_: "  doanh số   miền Tây ")
    assert (got["text"], got["duration_ms"]) == ("doanh số miền Tây", 1500)
    assert got["contrast"] >= 4  # reported, to check the threshold on real microphones


def test_the_transcript_is_told_our_names():
    seen = {}

    def model(audio, mime, vocabulary):
        seen.update(mime=mime, vocabulary=vocabulary)
        return "x"

    speech.transcribe(wav(1, 8000), "audio/wav", model)
    assert seen["mime"] == "audio/wav"
    assert {"Milo", "MT", "TT", "OOH", "NPP"} <= set(seen["vocabulary"])
    assert not any("hộp" in w or "carton" in w for w in seen["vocabulary"])  # no names to swap in


def test_a_broken_recording_or_a_down_model_is_said_so():
    from app.share import llm

    with pytest.raises(ValueError):
        speech.transcribe(b"not audio", "audio/wav", lambda *_: "x")

    def down(*_):
        raise llm.LLMUnavailable("quota")

    with pytest.raises(speech.SpeechUnavailable):
        speech.transcribe(wav(1, 8000), "audio/wav", down)


# -- the API ----------------------------------------------------------------------------


@pytest.fixture
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app import api

    spoken_by_service = []

    async def speak(text, lang):
        spoken_by_service.append((text, lang))
        return b"ID3-fake-mp3"

    def model(*_):
        return blank(metric="sales", period="last_week", filters={"region": "Mekong"})

    write_down = lambda *_: "doanh số miền Tây tuần rồi"  # noqa: E731
    monkeypatch.setattr(api, "state", api.State(None, tmp_path, model, write_down, speak))
    c = TestClient(api.create_app())
    c.spoken = spoken_by_service
    return c


@needs_data
def test_ask_then_listen_reads_only_the_logged_text(client):
    a = client.post("/api/v1/ask", json={"text": "doanh số miền Tây tuần rồi"}).json()
    assert a["status"] == "answered" and a["speech"]["audio_url"] == f"/api/v1/speech/{a['log_id']}"
    r = client.get(a["speech"]["audio_url"])
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg"
    assert client.spoken == [(a["speech"]["text"], "vi")]
    client.get(a["speech"]["audio_url"])  # made once, then kept
    assert len(client.spoken) == 1


@needs_data
def test_a_follow_up_keeps_the_conversation(client):
    first = client.post("/api/v1/ask", json={"text": "doanh số miền Tây tuần rồi"}).json()
    again = client.post(
        "/api/v1/ask", json={"text": "còn tuần trước?", "conversation_id": first["conversation_id"]}
    ).json()
    assert again["conversation_id"] == first["conversation_id"]


@needs_data
def test_transcribe_route(client):
    r = client.post(
        "/api/v1/speech/transcribe", files={"audio": ("q.wav", wav(1, 8000), "audio/wav")}
    )
    assert r.json()["text"] == "doanh số miền Tây tuần rồi" and r.json()["duration_ms"] == 1000
    r = client.post("/api/v1/speech/transcribe", files={"audio": ("q.wav", wav(1, 0), "audio/wav")})
    assert r.json()["text"] == ""
    r = client.post("/api/v1/speech/transcribe", files={"audio": ("q.wav", b"junk", "audio/wav")})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_request"


@needs_data
def test_errors_have_the_contract_shape(client):
    r = client.get("/api/v1/speech/A-20991231-0001")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = client.post("/api/v1/ask", json={"text": "  "})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_request"
    r = client.post("/api/v1/ask", json={})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_request"


@pytest.mark.skipif(
    not (ROOT / "dashboard/voice/index.html").exists(),
    reason="dashboard/voice/index.html is not in git (.gitignore has *.html)",
)
@needs_data
def test_the_voice_page_is_served(client):
    r = client.get("/voice/")
    assert r.status_code == 200 and "Ask by voice" in r.text
    assert client.get("/voice/voice.js").status_code == 200


# -- live round trips (edge-tts speaks, the model writes it back) ------------------------


@live
@needs_data
@pytest.mark.parametrize(("question", "form"), ANSWERS, ids=[q[:30] for q, _ in ANSWERS])
def test_live_the_spoken_answer_comes_back_with_its_numbers(bot, question, form):
    """What the voice says can be understood: speak it, write it back, the numbers survive."""
    a = answer(bot, question, form)
    said = a["speech"]["text"]
    try:
        audio = asyncio.run(speech.synthesize(said, a["lang"]))
    except speech.SpeechUnavailable as e:  # the service, not the text: said, not hidden
        pytest.skip(f"edge-tts gave no audio after its retries: {e}")
    back = speech.transcribe(audio, "audio/mpeg")["text"]
    assert values(said, a["lang"]) <= values(back, a["lang"]), back
    from app.ask import language

    assert language.detect(back) in (a["lang"], None), back  # not translated


def values(text: str, lang: str) -> set[float]:
    """The numbers of `text` as values: "4,0" and "4" are the same (vi decimal comma)."""
    out = set()
    for n in re.findall(r"\d[\d.,]*\d|\d", text):
        if lang == "vi" and not re.fullmatch(r"\d+(\.\d+)+", n):
            n = n.replace(".", "").replace(",", ".")  # 1.062 (thousands) / 34,76 (decimal)
        elif lang == "vi":
            n = n.replace(".", "")
        else:
            n = n.replace(",", "")
        out.add(round(float(n), 2))
    return out


LIVE_QUESTIONS = [
    ("vi", "Doanh số Milo hộp 180 miền Tây tuần trước so với cùng kỳ thế nào?",
     ["doanh số", "hộp 180", "miền tây", "tuần trước"]),
    ("vi", "Tỷ lệ điểm bán có hàng kênh truyền thống ở Hà Nội tuần rồi bao nhiêu phần trăm?",
     ["điểm bán", "hà nội", "tuần"]),
    ("en", "What were Milo sales in the Mekong Delta last week compared with last year?",
     ["sales", "mekong", "last week", "last year"]),
    ("en", "Numeric distribution of the RTD can 240 in Hanoi out of home last week",
     ["distribution", "240", "hanoi"]),
]  # fmt: skip


@live
@pytest.mark.parametrize(
    ("lang", "question", "keys"), LIVE_QUESTIONS, ids=[q[1][:30] for q in LIVE_QUESTIONS]
)
def test_live_a_spoken_question_is_written_down_with_its_key_words(lang, question, keys):
    from app.ask import language

    audio = asyncio.run(speech.synthesize(question, lang))
    text = speech.transcribe(audio, "audio/mpeg")["text"]
    assert all(k in text.lower() for k in keys), text
    assert language.detect(text) == lang


# -- the voice score's word error rate ---------------------------------------------------


def test_word_error_rate_counts_changed_added_and_missing_words():
    from scripts.eval_voice import word_error_rate

    assert word_error_rate("Doanh số miền Tây tuần trước?", "doanh số Miền Tây tuần trước") == 0
    assert word_error_rate("doanh số miền tây", "doanh thu miền tây") == 0.25  # one changed
    assert word_error_rate("sales last week", "sales of last week") == 1 / 3  # one added
    assert word_error_rate("sales last week", "sales week") == 1 / 3  # one missing


# -- the voice page's WAV encoder (dashboard/voice/wav.js), run in Node ------------------


@pytest.mark.skipif(not __import__("shutil").which("node"), reason="node is not installed")
def test_the_page_encoder_makes_a_wav_the_server_reads(tmp_path):
    """What a browser at 48 kHz sends: chunks of 4096 samples, down to 16 kHz mono 16-bit."""
    import subprocess

    from tests.test_tools import ROOT

    script = tmp_path / "enc.js"
    encoder = str(ROOT / "dashboard/voice/wav.js")
    script.write_text(
        encoding="utf-8",  # the repo path may hold non-ASCII letters; Windows defaults to cp1252
        data=f"""
        const {{ concat, downsample, wavBytes }} = require({encoder!r});
        const rate = 48000, chunks = [];
        for (let c = 0; c < 36; c++) {{             // 36 x 4096 samples: about 3 s
          const x = new Float32Array(4096);
          for (let i = 0; i < 4096; i++) {{
            const t = c * 4096 + i, on = Math.floor(t / rate * 1000) % 300 < 200;
            x[i] = (on ? 0.3 : 0.003) * Math.sin(2 * Math.PI * 220 * t / rate);
          }}
          chunks.push(x);
        }}
        require("fs").writeFileSync({str(tmp_path / "q.wav")!r},
          Buffer.from(wavBytes(downsample(concat(chunks), rate, 16000), 16000)));
        """,
    )
    subprocess.run(["node", str(script)], check=True)
    audio = (tmp_path / "q.wav").read_bytes()
    with wave.open(io.BytesIO(audio)) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2)
    got = speech.transcribe(audio, "audio/wav", lambda *_: "heard")
    assert got["text"] == "heard" and 3000 <= got["duration_ms"] <= 3100  # passes the guard
