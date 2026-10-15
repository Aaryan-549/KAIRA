# KAIRA Voice Module — Design & Plan

**Date:** 2026-08-14
**Status:** Approved, implementing
**Depends on:** `2026-08-14-fair-exhibit-kiosk-design.md` (the exhibit this attaches to)

## Goal

Let a fair visitor tap a button on the KAIRA tile, ask a spoken question about
Thapar or the showcased projects, and hear a spoken answer — fully offline,
grounded in the existing RAG corpus.

## Measured feasibility

All figures measured on the target machine (i5-13420H, RTX 4050 6 GB, 16 GB RAM)
during design, not estimated:

| Stage | Measured |
|---|---|
| STT — faster-whisper `small.en`, CUDA | **0.80 s** for 6.4 s of audio (0.12× realtime) |
| STT — same, CPU int8 fallback | 3.83 s (0.60× realtime) |
| RAG — cosine over 32×384 index | <0.05 s |
| LLM — `gemma3:4b` via Ollama, warm, 517-token prompt | **2.4 s total**, 43 tok/s |
| TTS — Piper `en_US-lessac-medium`, CPU | **0.64 s** for 6.4 s of speech (0.10× realtime) |
| **Round trip** | **≈3.5 s** |

Cold start is very different: 31 s model load + 50 s first prompt eval. The
service **must** warm both models at startup or the first visitor waits over a
minute. This is a fair-day requirement, not an optimisation.

### The CUDA detail that matters

`ctranslate2` (inside faster-whisper) requires `libcublas.so.12`. This machine
has system CUDA **13**, so a plain `device="cuda"` fails with
`Library libcublas.so.12 is not found`.

Ollama bundles CUDA 12 at `/usr/local/lib/ollama/cuda_v12/`, and cuDNN 9 is at
`/usr/lib`. Setting

```
LD_LIBRARY_PATH=/usr/local/lib/ollama/cuda_v12:/usr/lib
```

makes GPU STT work with **no additional installs**. The service sets this itself
and falls back to CPU int8 if CUDA still fails — a 4.8× slowdown but functional.

## Architecture

A standalone localhost service, independent of the exhibit page.

```
browser (push-to-talk)
  MediaRecorder → webm/opus blob
        │  POST /ask
        ▼
kaira_service/  (aiohttp, 127.0.0.1:8770)
  1. decode webm → 16 kHz mono PCM
  2. faster-whisper small.en          → transcript
  3. cosine top-4 over RAG/embeddings.npy → context
  4. gemma3:4b via Ollama (localhost:11434) → answer
  5. Piper en_US-lessac-medium        → wav
        │  { transcript, answer, audio (base64 wav) }
        ▼
browser plays the wav, shows transcript + answer
```

**Audio capture is in the browser, not the backend.** The kiosk is already a
browser, push-to-talk is already a UI affordance, and `localhost` is a secure
context so `getUserMedia` works without HTTPS. It also makes the backend
stateless and testable by POSTing a saved `.wav`.

### Deliberate simplifications

- **faster-whisper directly, not RealtimeSTT.** RealtimeSTT exists for continuous
  streaming with VAD; we have one discrete clip from a button press. The wrapper
  would add a dependency and a thread for nothing.
- **No CrossEncoder reranker.** `retrieval.py` uses `BAAI/bge-reranker-base`.
  Over a 32-chunk corpus, a reranker is a ~1 GB model earning nothing. Plain
  cosine top-4.
- **Piper, not Kokoro.** Kokoro sounds better but wants ~300 MB and more VRAM
  pressure. Piper runs on CPU in 63 MB at 0.10× realtime and leaves the 6 GB
  VRAM to gemma3 + whisper.
- **No streaming in v1.** A 3.5 s round trip with a clear "thinking" state is
  acceptable. Sentence-by-sentence streaming into TTS would cut first-audio to
  ~1.5 s and is the obvious next step, but it roughly doubles the client
  complexity. Ship the simple version, measure it in the hall.

## Hard constraints

1. **KAIRA can never break the showcase.** The exhibit probes `GET /health` at
   boot. Service absent or unhealthy → the Ask button is never rendered and the
   four tiles behave exactly as they do today. No errors, no dead button.
2. **No git commands.** Per `CLAUDE.md`.
3. **No internet at runtime.** Ollama, Whisper, Piper and the RAG index are all
   local. The only network traffic is to `127.0.0.1`.
4. **The exhibit page stays dependency-free.** The voice client is plain
   `fetch` + `MediaRecorder` + `Audio`. No new vendored libraries.

## Scope of answers

The corpus is 32 chunks from 14 documents covering Thapar and KAIRA. It does
**not** currently cover the bike lock, trading platform, or robo cage.

The system prompt restricts answers to retrieved context and instructs the model
to say it doesn't know rather than invent. On-screen copy reads "Ask about
Thapar Institute or KAIRA" so visitors don't expect general knowledge.

Adding the other three projects is a content task: drop paragraphs into
`documents/` and re-run `embedding_script.py`. No code change.

**Known STT quirk:** Whisper transcribes "KAIRA" as "Kyra"/"Cara". The service
applies a small alias map to the transcript before retrieval so the RAG lookup
still hits. This is why the existing codebase depended on `thefuzz`.

## Files

```
kaira_service/
  __init__.py
  config.py        # ports, model names, paths, LD_LIBRARY_PATH setup
  rag.py           # load index, embed query, cosine top-k, alias fixups
  llm.py           # Ollama client, prompt construction, warm-up
  stt.py           # faster-whisper wrapper w/ CUDA→CPU fallback
  tts.py           # Piper wrapper
  server.py        # aiohttp app: /health, /ask, /ask_text
  models/          # piper voice (.onnx + .json), gitignored
  run.sh           # launcher with LD_LIBRARY_PATH set
exhibit/
  voice.js         # NEW — push-to-talk client, state machine
  (main.js, detail.js, style.css, index.html modified)
tests/
  kaira_rag.test.mjs      # n/a — Python side tested by pytest-free asserts
kaira_service/selfcheck.py  # one runnable end-to-end check
```

## Task breakdown

**T1 — RAG core.** `config.py`, `rag.py`. Load `RAG/embeddings.npy` +
`chunks.npy`, embed a query with `BAAI/bge-small-en-v1.5`, cosine top-4, alias
fixups. Check: query "what is KAIRA" retrieves the about_kaira chunk.

**T2 — LLM.** `llm.py`. Ollama client, grounded prompt, `keep_alive: 30m`,
warm-up call, refusal when context is irrelevant. Check: grounded answer
mentions Thapar; off-topic question yields a "don't know".

**T3 — STT.** `stt.py`. faster-whisper with CUDA→CPU fallback and the
`LD_LIBRARY_PATH` fix; webm/ogg → PCM decode. Check: round-trip a Piper-generated
wav back to matching text.

**T4 — TTS.** `tts.py`. Piper load + synthesize to wav bytes. Voice downloaded
into `kaira_service/models/` at setup. Check: non-empty wav of plausible duration.

**T5 — Server.** `server.py`, `run.sh`. `/health`, `/ask` (audio), `/ask_text`
(typed fallback, also the test surface). Warm-up on boot. CORS for the exhibit
origin. Check: `selfcheck.py` posts a wav and asserts a full pipeline response.

**T6 — Exhibit client.** `voice.js` + wiring. Health probe gates the button.
Four-state machine (idle/listening/thinking/speaking), KAIRA's 3D screen tints
per state. Check: browser-driven test that the button appears only when healthy.

**T7 — Runbook.** README section: how to start both services, fair-day checks,
failure modes, how to extend the corpus.

## Out of scope

- Streaming token-by-token audio
- Wake word / open-mic listening (push-to-talk only — a fair hall destroys VAD)
- Face recognition, camera, person tracking, ZMQ — none of the old KAIRA runtime
- Conversation memory across questions (each question is independent in v1)
- Any change to the four-tile showcase behaviour
