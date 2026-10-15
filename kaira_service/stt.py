"""Speech-to-text via faster-whisper.

Not RealtimeSTT: that wrapper exists for continuous streaming with VAD, and we
receive one discrete clip from a push-to-talk button. It would add a dependency
and a background thread for nothing.
"""
from __future__ import annotations

import io
import logging
import time

from . import config

log = logging.getLogger(__name__)


class Transcriber:
    def __init__(self) -> None:
        self.model = None
        self.device = "unloaded"

    def load(self) -> str:
        """Load the model, preferring CUDA and falling back to CPU.

        CUDA needs libcublas.so.12; this machine has system CUDA 13, so the
        loader is pointed at Ollama's bundled CUDA 12 by config.apply_cuda_
        library_path() (also set in run.sh). Measured: CUDA 0.80s vs CPU 3.83s
        for the same 6.4s clip, so the fallback is ~4.8x slower but functional.
        """
        from faster_whisper import WhisperModel

        for device, compute in (("cuda", "float16"), ("cpu", "int8")):
            try:
                t0 = time.time()
                self.model = WhisperModel(config.STT_MODEL, device=device, compute_type=compute)
                # Constructing the model does not always touch CUDA; force a
                # tiny inference so a broken CUDA setup fails here, at startup,
                # rather than on the first visitor's question.
                import numpy as np

                self.model.transcribe(np.zeros(16000, dtype="float32"), beam_size=1)
                self.device = device
                log.info("STT loaded %s on %s in %.2fs", config.STT_MODEL, device, time.time() - t0)
                return device
            except Exception as e:
                log.warning("STT %s unavailable (%s), trying next", device, str(e)[:120])
                self.model = None

        raise RuntimeError("could not load faster-whisper on either CUDA or CPU")

    def transcribe(self, audio: bytes) -> str:
        """Transcribe an encoded audio clip (webm/opus, ogg, wav — PyAV decodes)."""
        if self.model is None:
            raise RuntimeError("Transcriber.load() was not called")

        segments, _ = self.model.transcribe(
            io.BytesIO(audio),
            beam_size=1,           # greedy: measurably faster, ample for short questions
            vad_filter=True,       # trims the silence around a button press
            condition_on_previous_text=False,
        )
        return " ".join(s.text for s in segments).strip()
