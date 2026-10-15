"""Text-to-speech via Piper.

Piper over Kokoro: Kokoro sounds better but wants ~300MB and more VRAM
pressure. Piper runs on CPU in a 63MB voice and was measured at 0.10x realtime
(0.64s to synthesise 6.4s of speech), leaving the 6GB of VRAM to gemma3 + whisper.
"""
from __future__ import annotations

import io
import logging
import subprocess
import sys
import time
import wave

from . import config

log = logging.getLogger(__name__)


def ensure_voice() -> bool:
    """Download the Piper voice if it is not already present. Returns True if available."""
    if config.PIPER_VOICE_PATH.exists():
        return True

    config.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    log.info("downloading piper voice %s ...", config.PIPER_VOICE)
    r = subprocess.run(
        [sys.executable, "-m", "piper.download_voices", config.PIPER_VOICE],
        cwd=config.MODELS_DIR, capture_output=True, text=True,
    )
    if r.returncode != 0:
        log.error("piper voice download failed: %s", (r.stderr or r.stdout)[-300:])
        return False
    return config.PIPER_VOICE_PATH.exists()


class Speaker:
    def __init__(self) -> None:
        self.voice = None

    def load(self) -> None:
        from piper import PiperVoice

        if not ensure_voice():
            raise RuntimeError(f"piper voice {config.PIPER_VOICE} unavailable")
        t0 = time.time()
        self.voice = PiperVoice.load(str(config.PIPER_VOICE_PATH))
        log.info("TTS loaded %s in %.2fs", config.PIPER_VOICE, time.time() - t0)

    def synthesize(self, text: str) -> bytes:
        """Render text to a complete WAV file in memory."""
        if self.voice is None:
            raise RuntimeError("Speaker.load() was not called")

        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            self.voice.synthesize_wav(text, w)
        return buf.getvalue()


def wav_duration(data: bytes) -> float:
    with wave.open(io.BytesIO(data)) as w:
        return w.getnframes() / float(w.getframerate())
