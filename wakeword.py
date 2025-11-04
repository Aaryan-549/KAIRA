import threading
import logging
import struct
import time

logger = logging.getLogger(__name__)

try:
    import pyaudio
    from pvporcupine import create as pv_create
    HAS_PV = True
except Exception:
    # pvporcupine or pyaudio not available - we'll fall back to no wakeword
    HAS_PV = False


class WakeWordDetector:
    """Simple wrapper around Picovoice Porcupine (pvporcupine).

    Notes:
    - This uses pvporcupine's built-in keywords by default (e.g. 'porcupine').
      If you want a custom wakeword like "hey kaira" you'll need to supply
      a custom keyword file and pass keyword_paths to pvporcupine.create.
    - If pvporcupine or pyaudio are not available this class will report
      that wakeword is unavailable and won't run. The caller should fall
      back to keyboard control in that case.
    """

    def __init__(self, on_wake=None, keywords=None, keyword_paths=None, sensitivity=0.5):
        self.on_wake = on_wake
        self._thread = None
        self._running = False
        self._porcupine = None
        self._pa = None
        self._stream = None
        self._keywords = keywords or ["porcupine"]
        self._keyword_paths = keyword_paths
        self._sensitivity = sensitivity

        if not HAS_PV:
            logger.warning("pvporcupine or pyaudio not available; wakeword disabled")
            return

        try:
            # create porcupine instance
            if self._keyword_paths:
                self._porcupine = pv_create(keyword_paths=self._keyword_paths, sensitivities=[self._sensitivity] * len(self._keyword_paths))
            else:
                self._porcupine = pv_create(keywords=self._keywords, sensitivities=[self._sensitivity] * len(self._keywords))
            self.frame_length = self._porcupine.frame_length
            self.sample_rate = self._porcupine.sample_rate
        except Exception as e:
            logger.exception(f"Failed to initialize Porcupine: {e}")
            self._porcupine = None

    def available(self):
        return HAS_PV and (self._porcupine is not None)

    def start(self):
        if not self.available():
            return False
        if self._running:
            return True

        try:
            self._pa = pyaudio.PyAudio()
            self._stream = self._pa.open(format=pyaudio.paInt16, channels=1, rate=self.sample_rate, input=True, frames_per_buffer=self.frame_length)
        except Exception as e:
            logger.exception(f"Failed to open audio stream for wakeword: {e}")
            self._stream = None
            return False

        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        logger.info("WakeWordDetector started")
        return True

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)
        try:
            if self._stream:
                self._stream.stop_stream(); self._stream.close(); self._stream = None
            if self._pa:
                self._pa.terminate(); self._pa = None
        except Exception:
            pass
        logger.info("WakeWordDetector stopped")

    def _run(self):
        # read PCM frames and feed into porcupine
        try:
            while self._running:
                pcm = self._stream.read(self.frame_length, exception_on_overflow=False)
                pcm_unpacked = struct.unpack_from("h" * self.frame_length, pcm)
                result = self._porcupine.process(pcm_unpacked)
                if result >= 0:
                    logger.info("Wake-word detected")
                    try:
                        if self.on_wake:
                            self.on_wake()
                    except Exception:
                        logger.exception("Error calling on_wake callback")
                    # debounce: wait a short time to avoid duplicate triggers
                    time.sleep(0.6)
        except Exception as e:
            logger.exception(f"Error in wakeword loop: {e}")
        finally:
            self._running = False
