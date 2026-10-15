"""Central configuration for the KAIRA voice service.

Importing this module also fixes the CUDA library path — see CUDA_LIB_DIRS.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVICE_DIR = ROOT / "kaira_service"
MODELS_DIR = SERVICE_DIR / "models"

# -- RAG -------------------------------------------------------------------
EMBEDDINGS_PATH = ROOT / "RAG" / "embeddings.npy"
CHUNKS_PATH = ROOT / "RAG" / "chunks.npy"
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
# BGE is asymmetric: passages embedded bare, queries carry this prefix.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
TOP_K = 4
# Backstop, calibrated against measured scores on this corpus (2026-08-14):
#   on-topic  (6 queries): min 0.646, mean 0.697
#   off-topic (5 queries): max 0.559, mean 0.521
# 0.58 sits in that gap, biased low so an oddly-phrased but valid question is
# still attempted. Note BGE has a high similarity floor — even gibberish scores
# ~0.55 — so this gate is a backstop, NOT the primary defence. The real refusal
# comes from the LLM prompt, which is told to decline when the retrieved context
# does not answer the question. Re-measure this if the corpus changes.
MIN_SCORE = 0.58

# -- LLM -------------------------------------------------------------------
OLLAMA_URL = os.environ.get("KAIRA_OLLAMA_URL", "http://127.0.0.1:11434")

# qwen3.5:2b with thinking DISABLED. Measured head-to-head against gemma3:4b on
# this 6GB card (2026-08-14), same RAG prompt:
#
#   model                    VRAM      grounded answer   refuses off-topic
#   gemma3:4b                3808 MiB  2.83s / 36 tok    yes
#   qwen3.5:2b think=False   3430 MiB  2.03s / 62 tok    yes
#   qwen3.5:2b default       3430 MiB  EMPTY             no
#
# The 2b is smaller AND faster AND still refuses correctly. It only looked
# unusable before because qwen3.5 is a reasoning model: left to itself it spends
# the entire token budget on internal thinking and emits nothing. LLM_THINK
# below is what makes it viable — do not remove it.
LLM_MODEL = os.environ.get("KAIRA_LLM_MODEL", "qwen3.5:2b")
# Sent unconditionally; verified harmless on non-reasoning models like gemma3.
LLM_THINK = False
LLM_KEEP_ALIVE = "30m"
# Short answers are a double win: less time generating AND less time
# synthesising, since TTS duration scales with answer length. Measured ~5.0s
# round trip at 160 tokens; shorter answers also suit a noisy fair stand where
# nobody listens to a paragraph.
# qwen3.5:2b is markedly more verbose than gemma3 and will consume whatever
# budget it is given: at 110 it produced a 22.7s spoken answer, truncated
# mid-sentence. Answers are also trimmed to the last complete sentence — a
# clipped half-sentence read aloud sounds broken.
LLM_NUM_PREDICT = 80
# Enforced in code, not by asking nicely: told "at most about 35 words",
# qwen3.5:2b returned 44 — 22 seconds of speech.
#
# Capping sentences alone was not enough either: qwen writes ~22-word sentences,
# so two of them still ran 44 words / 23.5s. If the two-sentence answer exceeds
# LLM_MAX_WORDS it is cut to one sentence, which lands around 10-12s — about the
# limit of what a standing visitor at a noisy stand will actually listen to.
LLM_MAX_SENTENCES = 2
LLM_MAX_WORDS = 32
LLM_TEMPERATURE = 0.3

# keep_alive alone proved insufficient: a warm model was still evicted between
# requests (one measured cold hit of 17.6s vs 2.9s warm), most likely VRAM
# pressure from Whisper sharing the 6GB card. This pings Ollama on an interval
# to keep gemma3 resident during quiet spells at the stand.
LLM_PING_SECONDS = 240

# -- STT -------------------------------------------------------------------
STT_MODEL = os.environ.get("KAIRA_STT_MODEL", "small.en")

# ctranslate2 (inside faster-whisper) links against libcublas.so.12. This
# machine ships system CUDA 13, so plain device="cuda" fails with
# "Library libcublas.so.12 is not found". Ollama bundles CUDA 12 and cuDNN 9
# lives in /usr/lib, so pointing the loader at both gives GPU STT with no
# additional installs. Falls back to CPU int8 if this still fails (~4.8x slower).
CUDA_LIB_DIRS = [
    "/usr/local/lib/ollama/cuda_v12",
    "/usr/lib",
]

# -- TTS -------------------------------------------------------------------
PIPER_VOICE = os.environ.get("KAIRA_PIPER_VOICE", "en_US-lessac-medium")
PIPER_VOICE_PATH = MODELS_DIR / f"{PIPER_VOICE}.onnx"

# -- Server ----------------------------------------------------------------
HOST = "127.0.0.1"
PORT = int(os.environ.get("KAIRA_PORT", "8770"))

# The exhibit is served from a different port, so the browser treats it as a
# cross-origin request.
ALLOWED_ORIGINS = ["http://localhost:8000", "http://127.0.0.1:8000"]


def apply_cuda_library_path() -> None:
    """Prepend the CUDA 12 directories to LD_LIBRARY_PATH.

    Must run before ctranslate2 loads its shared objects. run.sh also sets this
    so the loader sees it at process start; this is the belt-and-braces path for
    anyone importing the module directly.
    """
    existing = os.environ.get("LD_LIBRARY_PATH", "")
    parts = [d for d in CUDA_LIB_DIRS if os.path.isdir(d)]
    if not parts:
        return
    if existing:
        parts.append(existing)
    os.environ["LD_LIBRARY_PATH"] = ":".join(parts)


apply_cuda_library_path()
