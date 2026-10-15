#!/usr/bin/env bash
# Start the KAIRA voice service. Requires ollama to be running.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$DIR")"

# ctranslate2 (faster-whisper) links against libcublas.so.12, but this machine
# ships system CUDA 13. Ollama bundles CUDA 12; cuDNN 9 is in /usr/lib. Setting
# this before the process starts gives GPU speech recognition with no extra
# installs. Without it faster-whisper silently falls back to CPU (~4.8x slower).
export LD_LIBRARY_PATH="/usr/local/lib/ollama/cuda_v12:/usr/lib:${LD_LIBRARY_PATH:-}"

if ! curl -sf http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  echo "Ollama is not running. Start it first:  ollama serve" >&2
  exit 1
fi

cd "$ROOT"
exec uv run --no-project \
  --with aiohttp --with numpy --with sentence-transformers \
  --with faster-whisper --with piper-tts \
  python3 -m kaira_service.server
