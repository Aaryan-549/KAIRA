"""KAIRA voice service — localhost only.

Endpoints:
  GET  /health    -> readiness, used by the exhibit to decide whether to show
                     the Ask button at all. The exhibit must work without us.
  POST /ask       -> multipart/form-data or raw body: an audio clip. Full
                     pipeline: STT -> RAG -> LLM -> TTS.
  POST /ask_text  -> JSON {"question": "..."}: skips STT. Also the test surface.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import time

from aiohttp import web

from . import config, llm, tts
from .rag import Retriever, normalize_query
from .stt import Transcriber

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("kaira")

STATE: dict = {"ready": False, "detail": "starting", "stt_device": None}


def _cors(request: web.Request, resp: web.Response) -> web.Response:
    origin = request.headers.get("Origin", "")
    if origin in config.ALLOWED_ORIGINS:
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        resp.headers["Access-Control-Allow-Methods"] = "POST, GET, OPTIONS"
    return resp


@web.middleware
async def cors_mw(request, handler):
    if request.method == "OPTIONS":
        return _cors(request, web.Response(status=204))
    return _cors(request, await handler(request))


async def health(request: web.Request) -> web.Response:
    return web.json_response({
        "ready": STATE["ready"],
        "detail": STATE["detail"],
        "stt_device": STATE["stt_device"],
        "llm_model": config.LLM_MODEL,
    })


def _pipeline(question: str) -> dict:
    """RAG -> LLM -> TTS. Shared by /ask and /ask_text."""
    t0 = time.time()
    context, hits = request_state["rag"].context_for(question)
    t_rag = time.time()

    # Give the LLM the alias-corrected question, not the raw transcript.
    # Whisper hears "KAIRA" as "Kyra", and feeding that through produced answers
    # like "Kyara, also known as KAIRA..." — the model parroting the mishearing
    # back at the visitor. The raw transcript is still what gets displayed.
    answer = llm.answer(normalize_query(question), context)
    t_llm = time.time()

    wav = request_state["tts"].synthesize(answer)
    t_tts = time.time()

    return {
        "question": question,
        "answer": answer,
        "audio": base64.b64encode(wav).decode(),
        "audio_mime": "audio/wav",
        "grounded": bool(context.strip()),
        "top_score": round(hits[0].score, 3) if hits else 0.0,
        "timings": {
            "rag": round(t_rag - t0, 3),
            "llm": round(t_llm - t_rag, 3),
            "tts": round(t_tts - t_llm, 3),
        },
    }


async def ask_text(request: web.Request) -> web.Response:
    if not STATE["ready"]:
        return web.json_response({"error": STATE["detail"]}, status=503)
    body = await request.json()
    question = (body.get("question") or "").strip()
    if not question:
        return web.json_response({"error": "empty question"}, status=400)

    # Off the event loop: the pipeline is blocking CPU/GPU work.
    out = await asyncio.to_thread(_pipeline, question)
    return web.json_response(out)


async def ask(request: web.Request) -> web.Response:
    if not STATE["ready"]:
        return web.json_response({"error": STATE["detail"]}, status=503)

    if request.content_type and request.content_type.startswith("multipart/"):
        reader = await request.multipart()
        field = await reader.next()
        audio = await field.read()
    else:
        audio = await request.read()

    if not audio:
        return web.json_response({"error": "empty audio"}, status=400)

    t0 = time.time()
    transcript = await asyncio.to_thread(request_state["stt"].transcribe, audio)
    t_stt = time.time() - t0

    if not transcript.strip():
        # Nothing intelligible — usually a mis-tap or hall noise. Say so rather
        # than sending an empty question down the pipeline.
        return web.json_response({
            "question": "", "answer": "Sorry, I didn't catch that. Please try again.",
            "audio": None, "grounded": False, "timings": {"stt": round(t_stt, 3)},
        })

    out = await asyncio.to_thread(_pipeline, transcript)
    out["timings"]["stt"] = round(t_stt, 3)
    return web.json_response(out)


request_state: dict = {}


async def _keep_model_resident() -> None:
    """Ping Ollama periodically so gemma3 stays in VRAM.

    keep_alive alone was not enough: a warm model was still evicted between
    requests (17.6s cold vs 2.9s warm, measured), most likely VRAM pressure from
    Whisper sharing the 6GB card. A visitor arriving after a quiet spell would
    otherwise wait ~18s for the first answer.
    """
    while True:
        await asyncio.sleep(config.LLM_PING_SECONDS)
        try:
            await asyncio.to_thread(llm.warm)
            log.debug("kept %s resident", config.LLM_MODEL)
        except Exception as e:
            log.warning("keep-alive ping failed: %s", str(e)[:120])


async def on_cleanup(app: web.Application) -> None:
    task = app.get("pinger")
    if task:
        task.cancel()


async def on_startup(app: web.Application) -> None:
    """Load everything and warm the LLM before reporting ready.

    Cold start was measured at 31s model load + 50s first prompt eval. Without
    this, the first visitor at the fair waits over a minute.
    """
    try:
        STATE["detail"] = "loading RAG index"
        request_state["rag"] = Retriever()
        # Force the embedder to load now, not on the first question.
        request_state["rag"].search("warm up")

        STATE["detail"] = "loading speech recognition"
        t = Transcriber()
        STATE["stt_device"] = t.load()
        request_state["stt"] = t

        STATE["detail"] = "loading speech synthesis"
        s = tts.Speaker()
        s.load()
        request_state["tts"] = s

        STATE["detail"] = "checking language model"
        ok, msg = llm.health()
        if not ok:
            STATE["detail"] = msg
            log.error("LLM not ready: %s", msg)
            return

        STATE["detail"] = "warming language model"
        log.info("warmed LLM in %.1fs", llm.warm())

        STATE["ready"] = True
        STATE["detail"] = "ok"
        log.info("KAIRA ready — STT on %s, LLM %s", STATE["stt_device"], config.LLM_MODEL)

        app["pinger"] = asyncio.create_task(_keep_model_resident())
    except Exception as e:
        STATE["detail"] = f"startup failed: {e}"
        log.exception("startup failed")


def build_app() -> web.Application:
    app = web.Application(middlewares=[cors_mw], client_max_size=32 * 1024 * 1024)
    app.router.add_get("/health", health)
    app.router.add_post("/ask", ask)
    app.router.add_post("/ask_text", ask_text)
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)
    return app


if __name__ == "__main__":
    web.run_app(build_app(), host=config.HOST, port=config.PORT)
