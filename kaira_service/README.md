# KAIRA Voice Service

Offline speech Q&A for the fair exhibit. Push-to-talk → transcript → RAG →
local LLM → spoken answer. No internet at any point.

**This service is optional.** The exhibit checks `/health` at boot; if this is
not running, the Ask button never appears and the four-tile showcase behaves
exactly as it does without it. KAIRA can never break the showcase.

## Run it

Two processes, in this order:

```bash
ollama serve                 # terminal 1 — must be up first
./kaira_service/run.sh       # terminal 2
```

Then the exhibit as usual (`./exhibit/run.sh`).

Ready in about 35–65 s. Watch for:

```
KAIRA ready — STT on cuda, LLM qwen3.5:2b
```

**`STT on cuda` matters.** If it says `cpu`, speech recognition is ~4.8× slower
(3.8 s vs 0.8 s). See the CUDA note below.

## Smoke test

```bash
uv run --no-project python3 -m kaira_service.selfcheck
```

Exits non-zero on failure, so it works as a fair-morning check. Pass a
`.wav`/`.webm` path as an argument to also exercise the speech path.

## Measured performance

On the target machine (i5-13420H, RTX 4050 6 GB), warm:

| Stage | Time |
|---|---|
| STT (faster-whisper `small.en`, CUDA) | 0.7–0.85 s |
| RAG (cosine over 32×384) | ~0.05 s |
| LLM (`qwen3.5:2b`, thinking off) | 1.5–2.5 s |
| TTS (Piper) | 1.1–1.9 s |
| **Total** | **2.8–3.2 s** |

Answers land at 18–27 words / 7–12 s of speech.

Cold is completely different — 31 s model load plus ~50 s first prompt eval —
which is why the service warms both models at startup and pings Ollama every
4 minutes.

## The CUDA detail

`ctranslate2` (inside faster-whisper) links against `libcublas.so.12`. This
machine has system CUDA **13**, so a plain `device="cuda"` fails with
`Library libcublas.so.12 is not found`.

Ollama bundles CUDA 12 at `/usr/local/lib/ollama/cuda_v12/`, and cuDNN 9 is in
`/usr/lib`. `run.sh` sets:

```
LD_LIBRARY_PATH=/usr/local/lib/ollama/cuda_v12:/usr/lib
```

which gives GPU speech recognition with **no additional installs**. If you ever
start the service without `run.sh`, expect the CPU fallback.

## Why these choices

- **`qwen3.5:2b` with `think: false`.** Measured head-to-head against
  `gemma3:4b` on this 6GB card, same RAG prompt:

  | model | VRAM | grounded answer | refuses off-topic |
  |---|---|---|---|
  | `gemma3:4b` | 3808 MiB | 2.83s / 36 tok | yes |
  | `qwen3.5:2b` think=False | **3430 MiB** | **2.03s / 62 tok** | yes |
  | `qwen3.5:2b` default | 3430 MiB | **EMPTY** | no |

  Smaller *and* faster *and* it still refuses correctly. It is only usable with
  thinking disabled — left to itself, qwen3.5 spends the whole token budget on
  internal reasoning and emits nothing. **Do not remove `LLM_THINK = False`.**

- **Answer length is enforced in code, not by prompting.** Told "at most about
  35 words", qwen returned 44 — 22 seconds of speech. `shorten()` caps to two
  sentences, then to one if still over `LLM_MAX_WORDS`.
- **faster-whisper directly, not RealtimeSTT.** RealtimeSTT exists for
  continuous streaming with voice-activity detection. We get one discrete clip
  from a button press, so the wrapper would add a dependency and a thread for
  nothing.
- **No CrossEncoder reranker.** `retrieval.py` loads `bge-reranker-base`. Over a
  32-chunk corpus that is a ~1 GB model earning nothing. Plain cosine top-4.
- **Piper, not Kokoro.** Kokoro sounds better but wants ~300 MB and more VRAM.
  Piper is 63 MB on CPU at 0.13× realtime, leaving the 6 GB card to the LLM and
  Whisper (measured 3161 MiB of 6141 with both resident).
- **Push-to-talk, never open-mic.** A fair hall destroys voice-activity
  detection. A button also removes any need for a wake word.

## What it will and won't answer

The corpus is 32 chunks from 14 documents in `documents/`, covering Thapar
Institute and KAIRA. It does **not** cover the bike lock, trading platform, or
robo cage.

Two layers stop it improvising:

1. A retrieval score gate (`MIN_SCORE`), calibrated on measured scores —
   on-topic questions scored min 0.646, off-topic max 0.559, so the gate sits at
   0.58. This is only a backstop: BGE has a high similarity floor and even
   gibberish scores ~0.55.
2. **The real defence** — the system prompt tells the model to answer only from
   the retrieved context and to decline otherwise. Verified: given deliberately
   irrelevant context, it refuses instead of inventing.

### Adding the other projects

Content task, no code change:

```bash
# 1. Write documents/bike_lock.md, documents/trading_platform.md, etc.
# 2. Rebuild the index
uv run python3 embedding_script.py
# 3. Restart the service
```

Then re-measure the score separation and adjust `MIN_SCORE` in `config.py` if
the corpus has grown a lot.

**Known STT quirk:** Whisper hears "KAIRA" as "Kyra"/"Cara". `rag.py` applies an
alias map before retrieval so the lookup still hits; the visitor sees the raw
transcript. Add new aliases there if you notice others.

## Fair-day checklist

1. `ollama serve`, then `./kaira_service/run.sh`; wait for `KAIRA ready`
2. Confirm the log says **`STT on cuda`**, not `cpu`
3. Run `selfcheck` — must exit 0
4. Open the exhibit, tap KAIRA, confirm the Ask button appears
5. Hold the button, ask "What is KAIRA?", confirm you hear an answer
6. **Unplug the network and repeat** — behaviour must be identical
7. Kill the service and confirm the four tiles still work with no Ask button

## Failure modes

| Symptom | Cause / fix |
|---|---|
| No Ask button | Service not running or not ready. `curl localhost:8770/health` |
| Log says `STT on cpu` | Started without `run.sh`, so `LD_LIBRARY_PATH` is unset |
| First answer takes ~18 s | Model was evicted from VRAM. The 4-minute pinger should prevent this; check the log for `keep-alive ping failed` |
| "Ollama is not running" | `ollama serve` in another terminal |
| Answers everything with "I don't have that in my notes" | Corpus doesn't cover the topic, or `MIN_SCORE` is too high after a corpus change |
| Mic permission prompt in kiosk | Chromium needs the permission granted once for `http://localhost:8000`; it persists in the profile |

## Files

| File | Responsibility |
|---|---|
| `config.py` | All tunables; also fixes `LD_LIBRARY_PATH` on import |
| `rag.py` | Index load, query embedding, cosine top-k, STT alias fixups |
| `llm.py` | Ollama client, grounded prompt, answer shortening, warm-up |
| `stt.py` | faster-whisper with CUDA→CPU fallback |
| `tts.py` | Piper load and synthesis |
| `server.py` | `/health`, `/ask`, `/ask_text`, startup warm-up, keep-alive pinger |
| `selfcheck.py` | End-to-end smoke test |
| `models/` | Piper voice, downloaded on first run (gitignored) |
