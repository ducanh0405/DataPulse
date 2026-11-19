"""Score voice once: recorded questions, through speech to text, then Ask (voice step V6).

Each question in tests/eval/voice_questions.yaml has the sentence read aloud (`said`), its
language, and the same `expected` part as the typed sets. Its recording is
tests/eval/voice/<id>.wav: 16-bit mono WAV, as the voice page saves it ("Save recording").
The recordings are a person's voice: they stay out of git (.gitignore); only the report is kept.

For each question: the recording is written down (`speech.transcribe`, the real model); the
transcript is compared with `said` (word error rate); then the transcript goes to Ask in the
same conversation as the question it follows, and Ask's answer is scored with the scorer of
the typed sets (`scripts/eval_ask.py`). A question counts as right when Ask's answer is right
and in the question's language; the transcript may differ from `said` in small words.

Honest score (question_prompts.md): questions from a separate chat, `expected` written before
the first run, the first run is the one kept.

    uv run python scripts/eval_voice.py          # all questions
    uv run python scripts/eval_voice.py v01 v02  # some of them

ALL DATA IS SYNTHETIC. Uses the model in config/demo.toml and the key in .env.
"""

from __future__ import annotations

import re
import sys
import tempfile
import time
import unicodedata
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.ask.assistant import Assistant  # noqa: E402
from app.share import audit, settings, speech  # noqa: E402
from scripts.eval_ask import SAFE_MISS, WRONG_SHOWN, effect, score  # noqa: E402

QUESTIONS = ROOT / "tests" / "eval" / "voice_questions.yaml"
RECORDINGS = ROOT / "tests" / "eval" / "voice"
RESULTS = ROOT / "tests" / "eval" / "results"
PAUSE_SECONDS = 4  # two model requests per question; stay under the free-tier rate


def words(text: str) -> list[str]:
    """Lower case, no punctuation, Unicode NFC: what "the same words" means here."""
    text = unicodedata.normalize("NFC", text.lower())
    return re.findall(r"\w+", text)


def word_error_rate(said: str, heard: str) -> float:
    """Edits (word changed, added or missing) over the words said."""
    a, b = words(said), words(heard)
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[len(b)] / max(1, len(a))


def main(args: list[str]) -> int:
    items = yaml.safe_load(QUESTIONS.read_text(encoding="utf-8")) or []
    if args:
        wanted = set(args) | {q["follows"] for q in items if q["id"] in args and q.get("follows")}
        items = [q for q in items if q["id"] in wanted]
    if not items:
        raise SystemExit(f"no questions in {QUESTIONS.relative_to(ROOT)}")
    for q in items:
        if "expected" not in q:
            raise SystemExit(f"{q['id']} has no expected part: write it before scoring")
        if not (RECORDINGS / f"{q['id']}.wav").exists():
            raise SystemExit(f"no recording tests/eval/voice/{q['id']}.wav")
    log_dir = Path(tempfile.mkdtemp(prefix="eval_voice_"))
    bot = Assistant(log_dir=log_dir)
    conversation: dict[str, str] = {}
    rows = []
    for q in items:
        audio = (RECORDINGS / f"{q['id']}.wav").read_bytes()
        heard = speech.transcribe(audio, "audio/wav")["text"]
        wer = word_error_rate(q["said"], heard)
        if not heard:
            rows.append((q, heard, wer, None, ["nothing heard"], ""))
            print(f"MISS {q['id']}  nothing heard")
            continue
        cid = conversation.get(q.get("follows")) if q.get("follows") else None
        answer = bot.ask(heard, cid)
        conversation[q["id"]] = answer["conversation_id"]
        record = audit.read(log_dir)[-1]
        misses = score(q["expected"], answer, record, bot.store)
        if answer["lang"] != q["lang"]:
            misses.append(f"language: expected {q['lang']!r}, got {answer['lang']!r}")
        rows.append((q, heard, wer, answer, misses, effect(misses, answer, record)))
        print(f"{'ok  ' if not misses else 'MISS'} {q['id']}  WER {wer:.0%}  heard: {heard[:60]}")
        time.sleep(PAUSE_SECONDS)
    path = report(rows)
    right = sum(1 for r in rows if not r[4])
    print(f"\n{right}/{len(rows)} right. Report: {path.relative_to(ROOT)}")
    return 0


def report(rows: list) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    when = datetime.now(audit.TZ)
    path = RESULTS / f"voice-{when:%Y%m%d-%H%M%S}.md"
    right = sum(1 for r in rows if not r[4])
    exact = sum(1 for r in rows if r[2] == 0)
    mean_wer = sum(r[2] for r in rows) / len(rows)
    wrong = sum(1 for r in rows if r[5] == WRONG_SHOWN)
    safe = sum(1 for r in rows if r[5] == SAFE_MISS)
    cfg = settings.config()
    lines = [
        f"# Voice score, {when:%d/%m/%Y %H:%M}",
        "",
        "Synthetic data. Written by `scripts/eval_voice.py`.",
        "",
        f"- Questions: `{QUESTIONS.relative_to(ROOT)}`; recordings kept out of git",
        f"- Speech to text: `{cfg['llm']['model']}`; Ask: the same model",
        f"- Right (answer right and in the question's language): **{right} of {len(rows)}**",
        f"- Transcripts word for word: {exact} of {len(rows)}; mean word error rate {mean_wer:.0%}",
        f"- Misses by effect: **{wrong} {WRONG_SHOWN}**, {safe} {SAFE_MISS}",
        "",
        "| Id | Lang | Said | Heard | WER | Answer | Misses |",
        "|---|---|---|---|---|---|---|",
    ]
    for q, heard, wer, answer, misses, _ in rows:
        status = answer["status"] if answer else "-"
        cells = [q["id"], q["lang"], q["said"], heard or "(nothing)", f"{wer:.0%}", status,
                 "; ".join(misses) or "right"]  # fmt: skip
        lines.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
