"""HTTP API (docs/api-docs/api-contract.md, base path /api/v1). Demo: one machine, no sign-in.

NOTE FOR ĐỨC ANH (19/11/2026, Bảo): this first version holds only what voice needs: Ask
(`POST /ask`) and speech (`POST /speech/transcribe`, `GET /speech/{log_id}`), plus the voice
page at /voice/. The brief, alert, status and log routes of the contract are yours to add here
(the contract is yours too); nothing in this file decides their shape. The error shape and
the one-Store-per-process rule below are meant for every route.

Run:  uv run uvicorn app.api:create_app --factory --port 8000   then open http://localhost:8000/
(the browser allows the microphone on localhost or HTTPS only).

One Store and one Assistant per process: conversation memory lives in the Assistant (lost on
restart, as the contract says). DuckDB connections are not safe across threads, so Ask runs
one question at a time.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.share import audit, speech

ROOT = Path(__file__).resolve().parent.parent
VOICE_PAGE = ROOT / "dashboard" / "voice"


class AskRequest(BaseModel):
    text: str
    conversation_id: str | None = None


def error(code: str, message: str, status: int) -> JSONResponse:
    """The contract's error shape: {"error": {"code", "message"}}."""
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


def create_app(
    assistant=None,
    log_dir: Path = audit.LOG_DIR,
    write_down: Callable | None = None,
    speak: Callable | None = None,
) -> FastAPI:
    """The app. Tests pass an Assistant, a log folder and fakes for the model's transcript
    (`write_down`) and the speech service (`speak`)."""
    if assistant is None:
        from app.ask.assistant import Assistant

        assistant = Assistant(log_dir=log_dir)
    lock = threading.Lock()
    api = FastAPI(title="DataPulse", docs_url="/api/v1/docs", openapi_url="/api/v1/openapi.json")

    @api.exception_handler(RequestValidationError)
    async def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
        return error("invalid_request", "; ".join(str(x.get("msg")) for x in e.errors()), 400)

    @api.exception_handler(Exception)
    async def internal(_: Request, e: Exception) -> JSONResponse:
        return error("internal", f"{type(e).__name__}: {e}", 500)

    @api.post("/api/v1/ask")
    def ask(req: AskRequest):
        """An Ask answer (refusals too, with HTTP 200), in the language of the question."""
        if not req.text.strip():
            return error("invalid_request", "text is empty", 400)
        with lock:
            return assistant.ask(req.text, req.conversation_id)

    @api.post("/api/v1/speech/transcribe")
    def transcribe(audio: Annotated[UploadFile, File()]):
        """The words of a recording: {"text", "duration_ms"}. "" when nothing was said."""
        data = audio.file.read()
        try:
            return speech.transcribe(data, audio.content_type or "audio/wav", write_down)
        except ValueError as e:
            return error("invalid_request", str(e), 400)
        except speech.SpeechUnavailable as e:
            return error("service_unavailable", str(e), 503)

    @api.get("/api/v1/speech/{log_id}")
    async def speech_audio(log_id: str):
        """MP3 of the spoken text logged for `log_id`; never of text sent by a client."""
        try:
            audio = await speech.audio_for(log_id, log_dir, speak)
        except speech.NoSpeech:
            return error("not_found", f"no speech text for {log_id}", 404)
        except speech.SpeechUnavailable as e:
            return error("service_unavailable", str(e), 503)
        return Response(audio, media_type="audio/mpeg")

    @api.get("/", include_in_schema=False)
    def home():
        return RedirectResponse("/voice/")

    if VOICE_PAGE.exists():
        api.mount("/voice", StaticFiles(directory=VOICE_PAGE, html=True), name="voice")
    return api
