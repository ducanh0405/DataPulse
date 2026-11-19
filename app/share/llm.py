"""The language model: the only module that calls it, so the provider is a one-file swap
(demo: Gemini in Google AI Studio; design target: an Azure-hosted model).

The model is used for two things here: filling a form whose every field is a fixed list, and
writing down what a recorded question says (voice). It never produces a number shown to the
user, and never answers the question it hears.
"""

from __future__ import annotations

import json
import time

from app.share import settings

# Overload and quota answers worth one more try, and how long to wait before each.
RETRY_ON = (
    "500",
    "503",
    "504",
    "429",
    "INTERNAL",
    "UNAVAILABLE",
    "DEADLINE_EXCEEDED",
    "RESOURCE_EXHAUSTED",
)
RETRY_WAIT_SECONDS = (2, 6)


class LLMUnavailable(Exception):  # noqa: N818 - the service is down, not a bug
    """No key, no network, a quota hit, or an answer that is not the form."""


def fill_form(instructions: str, question: str, schema: dict) -> dict:
    """Ask the model to fill `schema` (a JSON schema) for `question`."""
    cfg = settings.config()["llm"]
    key = settings.secret("GEMINI_API_KEY")
    if not key:
        raise LLMUnavailable("GEMINI_API_KEY is not set (see .env.example)")
    from google import genai  # imported here so the rest of the app runs without it
    from google.genai import types

    for wait in (*RETRY_WAIT_SECONDS, None):
        try:
            return _call(genai, types, cfg, key, instructions, question, schema)
        except Exception as e:  # noqa: BLE001 - any failure means "no answer from the model"
            if wait is None or not any(code in str(e) for code in RETRY_ON):
                raise LLMUnavailable(f"{type(e).__name__}: {e}") from e
            time.sleep(wait)
    raise AssertionError("unreachable")


def _call(genai, types, cfg: dict, key: str, instructions: str, question: str, schema: dict):
    client = genai.Client(
        api_key=key,
        http_options=types.HttpOptions(timeout=int(cfg["timeout_seconds"] * 1000)),
    )
    response = client.models.generate_content(
        model=cfg["model"],
        contents=question,
        config=types.GenerateContentConfig(
            system_instruction=instructions,
            response_mime_type="application/json",
            response_json_schema=schema,
            temperature=cfg["temperature"],
        ),
    )
    return json.loads(response.text)


TRANSCRIBE_INSTRUCTIONS = """You write down a spoken question for a sales data assistant.
Rules:
- Write exactly what is said, word for word, in the language it is said in. Vietnamese speech
  is written in Vietnamese with its diacritics; English speech is written in English, even
  when it names a Vietnamese place or product. Never translate, not even one word.
- Speakers mix in trade jargon (MT, TT, SKU, YoY): write it as they say it.
- Never answer the question, never add words, never correct the speaker.
- Write numbers as digits. When you hear one of these names, spell it this way (the list
  holds both languages; use the one being spoken): {vocabulary}
- If there is no speech (silence, noise), reply with nothing at all.
Reply with the transcript only."""


def transcribe(audio: bytes, mime_type: str, vocabulary: list[str]) -> str:
    """The words spoken in `audio`, or "" when nothing is said."""
    cfg = settings.config()["llm"]
    key = settings.secret("GEMINI_API_KEY")
    if not key:
        raise LLMUnavailable("GEMINI_API_KEY is not set (see .env.example)")
    from google import genai
    from google.genai import types

    instructions = TRANSCRIBE_INSTRUCTIONS.format(vocabulary=", ".join(vocabulary))
    for wait in (*RETRY_WAIT_SECONDS, None):
        try:
            client = genai.Client(
                api_key=key,
                http_options=types.HttpOptions(timeout=int(cfg["timeout_seconds"] * 1000)),
            )
            response = client.models.generate_content(
                model=cfg["model"],
                contents=[types.Part.from_bytes(data=audio, mime_type=mime_type)],
                config=types.GenerateContentConfig(
                    system_instruction=instructions, temperature=0.0
                ),
            )
            return (response.text or "").strip()
        except Exception as e:  # noqa: BLE001 - any failure means "no transcript"
            if wait is None or not any(code in str(e) for code in RETRY_ON):
                raise LLMUnavailable(f"{type(e).__name__}: {e}") from e
            time.sleep(wait)
    raise AssertionError("unreachable")
