"""Offline drop-in for liveapi.py: same ZMQ contract, local pipeline.

  PULL :5557  {"prompt": ...}            <- kaira_core (STT result)
  SUB  :5558  current_identity           <- face_reco/cv.py
  PUB  :5556  ai_transcription chunk/final, ai_audio (int16 mono 24kHz PCM)

RAG -> Ollama -> Piper, reusing kaira_service. Requires `ollama serve`.
"""
import io
import json
import logging
import threading
import time
import wave

import numpy as np
import zmq

from kaira_service import llm
from kaira_service.rag import Retriever, normalize_query
from kaira_service.tts import Speaker

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s brain: %(message)s")
log = logging.getLogger("brain")

PLAYBACK_RATE = 24000  # kaira_core opens its output stream at this rate
CHUNK_SAMPLES = 2400   # 100ms per ZMQ message, so the mouth animation tracks the audio

identity = {"name": "Unknown"}


def identity_worker(ctx):
    sub = ctx.socket(zmq.SUB)
    sub.connect("tcp://127.0.0.1:5558")
    sub.subscribe(b"current_identity")
    while True:
        _, payload = sub.recv_multipart()
        identity["name"] = json.loads(payload).get("identity", "Unknown")
        log.info("identity: %s", identity["name"])


def to_pcm24k(wav_bytes: bytes) -> np.ndarray:
    with wave.open(io.BytesIO(wav_bytes)) as w:
        rate = w.getframerate()
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    # ponytail: linear resample, fine for speech; use soxr if it ever sounds off
    n = int(len(pcm) * PLAYBACK_RATE / rate)
    return np.interp(np.linspace(0, len(pcm) - 1, n), np.arange(len(pcm)), pcm).astype(np.int16)


def main():
    rag, speaker = Retriever(), Speaker()
    speaker.load()
    rag.search("warmup")  # loads the embedding model now, not on the first question

    ctx = zmq.Context()
    pub = ctx.socket(zmq.PUB)
    pub.bind("tcp://127.0.0.1:5556")
    pull = ctx.socket(zmq.PULL)
    pull.bind("tcp://127.0.0.1:5557")
    threading.Thread(target=identity_worker, args=(ctx,), daemon=True).start()
    log.info("ready")

    def say(kind, text):
        pub.send_multipart([b"ai_transcription", json.dumps({"type": kind, "text": text}).encode()])

    while True:
        prompt = pull.recv_json().get("prompt", "").strip()
        if not prompt:
            continue
        t0 = time.time()
        try:
            context, _ = rag.context_for(prompt)
            question = normalize_query(prompt)
            if identity["name"] != "Unknown":
                question = f"(The visitor is {identity['name']}.) {question}"
            answer = llm.answer(question, context)
            pcm = to_pcm24k(speaker.synthesize(answer))
        except Exception as e:
            log.exception("pipeline failed")
            answer, pcm = "Sorry, my brain hiccuped. Please try again.", np.zeros(0, np.int16)
        log.info("%.2fs  Q=%r  A=%r", time.time() - t0, prompt, answer)

        say("chunk", answer)
        for i in range(0, len(pcm), CHUNK_SAMPLES):
            pub.send_multipart([b"ai_audio", pcm[i:i + CHUNK_SAMPLES].tobytes()])
        # Hold "speaking" until playback ends, so auto-listen doesn't record KAIRA's own voice.
        time.sleep(len(pcm) / PLAYBACK_RATE + 0.3)
        say("final", answer)


if __name__ == "__main__":
    main()
