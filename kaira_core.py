"""KAIRA voice loop with local speech: mic -> Whisper (local) -> Gemini text -> Piper (local) -> speaker.

Only text goes to Google: the transcript of what was said, recent conversation, the knowledge
files and who the camera sees. Audio never leaves the machine.

- Silero VAD (bundled with faster-whisper) decides when someone is speaking, so noise doesn't count.
- Gemini's answer is streamed and spoken sentence by sentence while the rest is still arriving.
- Talking over KAIRA stops it (barge-in); what you said becomes the next question.

The UI reads `state` via get_state() and calls enable_conversation_mode / start_recording /
stop_recording. Who is in front of the camera arrives from camera.py on ZMQ :5558.
"""
import io
import json
import logging
import os
import queue
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import wave
from collections import deque
from pathlib import Path

import numpy as np
import pyaudio
import zmq
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
for noisy in ("httpx", "httpx2", "huggingface_hub", "faster_whisper"):
    logging.getLogger(noisy).setLevel(logging.WARNING)
log = logging.getLogger("core")

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
API_KEY = os.environ.get("GEMINI_API_KEY", "")
CHAT_MODEL = os.environ.get("KAIRA_CHAT_MODEL", "gemini-2.5-flash")
WHISPER_MODEL = os.environ.get("KAIRA_WHISPER_MODEL", "base.en")
WHISPER_DEVICE = os.environ.get("KAIRA_WHISPER_DEVICE", "cpu")
PIPER_VOICE = os.environ.get("KAIRA_PIPER_VOICE", "en_US-lessac-medium")
VOICE_DIR = ROOT / "voices"

MIC_RATE, CHUNK = 16000, 1536   # 96ms mic chunks = 3 Silero windows of 512 samples
CHUNK_S = CHUNK / MIC_RATE
SPEECH_PROB = 0.5      # Silero probability that counts as speech
SILENCE_END = 0.8      # seconds of non-speech that end an utterance
PRE_ROLL = 3           # chunks kept from before speech started, so the first word isn't clipped
MAX_UTTERANCE = 15.0   # seconds
WAIT_FOR_SPEECH = 10.0 # seconds of nobody talking before the conversation ends
MAX_HISTORY = 6        # exchanges remembered
GREET_COOLDOWN = 300   # seconds before the same person is greeted again
# Barge-in: while KAIRA speaks, the mic needs BARGE_IN_CHUNKS consecutive chunks that are speech
# (Silero) AND louder than BARGE_IN_LEVEL, so KAIRA's own echo doesn't count. Without echo
# cancellation KAIRA's voice reaches the mic as speech, so these must be strict. start.sh turns on
# echo cancellation and relaxes them to 2 chunks above 500, measured against a real interruption.
BARGE_IN_LEVEL = float(os.environ.get("KAIRA_BARGE_IN_LEVEL", "4000"))
BARGE_IN_CHUNKS = int(os.environ.get("KAIRA_BARGE_IN_CHUNKS", "3"))
# Names Whisper would otherwise misspell.
WHISPER_HINT = "KAIRA, SatDog, Thapar Institute, TIET, DoSA, Dr. Meenakshi Rana, Dr. Shalini Batra, Shaurya."
# Sentence boundary, except after titles ("Dr. Batra" must stay one sentence).
SENTENCE_END = re.compile(r"(?<!\bDr\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bMrs\.)(?<!\bProf\.)(?<!\bSt\.)(?<=[.!?])\s+")

KNOWLEDGE = "\n\n".join(p.read_text() for p in sorted((ROOT / "knowledge").glob("*.md")))
SYSTEM = f"""You are KAIRA, a warm, friendly robot assistant built by students at Thapar Institute \
of Engineering and Technology. Your replies are spoken aloud by a speech synthesiser.
- Answer from the KNOWLEDGE below. If it does not cover the question, say so briefly and offer \
what you can talk about. Never invent facts about people.
- Keep answers to one to three short spoken sentences. No lists, markdown or emoji.
- You can see through a camera with face recognition; CAMERA below says who is in front of you \
right now. Use it to address people by name and to answer "who am I" or "who is here". Only \
call someone by a name CAMERA gives; never guess a name from the KNOWLEDGE.
- The visitor's words come from speech recognition and may contain mistakes; guess sensibly.

KNOWLEDGE:
{KNOWLEDGE}"""


def level(chunk: bytes) -> float:
    return float(np.sqrt(np.mean(np.frombuffer(chunk, np.int16).astype(np.float32) ** 2)))


def gemini_stream(contents, system):
    """Yield the answer text as it streams in."""
    body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
            "generationConfig": {"thinkingConfig": {"thinkingBudget": 0}}}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{CHAT_MODEL}:streamGenerateContent?alt=sse",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": API_KEY})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            for line in r:
                if line.startswith(b"data: "):
                    for part in json.loads(line[6:])["candidates"][0].get("content", {}).get("parts", []):
                        yield part.get("text", "")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Gemini HTTP {e.code}: {e.read()[:300]!r}") from None


def sentences(chunks):
    """Regroup streamed text into whole sentences."""
    buf = ""
    for chunk in chunks:
        buf += chunk
        *done, buf = SENTENCE_END.split(buf)
        yield from (s.strip() for s in done if s.strip())
    if buf.strip():
        yield buf.strip()


class Vad:
    """Silero speech probability per mic chunk, with the previous chunk as context."""
    def __init__(self):
        from faster_whisper.vad import get_vad_model
        self.model = get_vad_model()
        self.prev = np.zeros(CHUNK, np.float32)

    def reset(self):
        self.prev[:] = 0

    def __call__(self, data: bytes) -> float:
        cur = np.frombuffer(data, np.int16).astype(np.float32) / 32768.0
        probs = self.model(np.concatenate([self.prev, cur]))
        self.prev = cur
        return float(np.max(probs[-CHUNK // 512:]))


class KAIRACore:
    def __init__(self):
        if not API_KEY:
            raise SystemExit("GEMINI_API_KEY missing: put it in .env")
        self.state = {
            'display_text': "", 'kaira_response_text': "", 'normalized_amplitude': 0.0,
            'is_final_sentence': False, 'is_kaira_speaking': False, 'last_sentence_time': 0,
            'listening_state': 'WAITING', 'in_conversation_mode': False,
        }
        self.audio = pyaudio.PyAudio()
        self.identity = "Unknown"   # first recognised person, or "Unknown"
        self.people = []            # everyone recognised in frame
        self.unknown_faces = 0      # faces in frame KAIRA doesn't know
        self.last_greeted = {}
        self.history = []           # Gemini "contents" turns
        self.active = False
        self.running = False
        self._load_models()

    def _load_models(self):
        from faster_whisper import WhisperModel
        from piper import PiperVoice

        t0 = time.time()
        self.stt = WhisperModel(WHISPER_MODEL, device=WHISPER_DEVICE,
                                compute_type="int8" if WHISPER_DEVICE == "cpu" else "float16")
        voice = VOICE_DIR / f"{PIPER_VOICE}.onnx"
        if not voice.exists():
            VOICE_DIR.mkdir(exist_ok=True)
            log.info("downloading Piper voice %s", PIPER_VOICE)
            subprocess.run([sys.executable, "-m", "piper.download_voices", PIPER_VOICE], cwd=VOICE_DIR, check=True)
        self.tts = PiperVoice.load(str(voice))
        self.vad = Vad()
        log.info("speech models loaded in %.1fs (whisper %s on %s, piper %s)",
                 time.time() - t0, WHISPER_MODEL, WHISPER_DEVICE, PIPER_VOICE)

    # ---- API used by the UI -------------------------------------------------
    def get_state(self):
        return self.state.copy()

    def enable_conversation_mode(self, greeting=None):
        if self.active:
            return
        self.active = True
        self._set(in_conversation_mode=True)
        threading.Thread(target=self._conversation, args=(greeting,), daemon=True).start()

    def start_recording(self):
        self.enable_conversation_mode()

    def stop_recording(self, new_state='WAITING'):
        self.active = False

    def start(self):
        self.running = True
        threading.Thread(target=self._identity_listener, daemon=True).start()
        log.info("ready (chat=%s)", CHAT_MODEL)

    def stop(self):
        self.running = self.active = False
        time.sleep(0.3)
        self.audio.terminate()

    # ---- who is in front of the camera -------------------------------------
    def describe_people(self):
        known, n = self.people, self.unknown_faces
        if not known and not n:
            return "No one is in front of the camera."
        parts = list(known) + ([f"{n} person you don't recognise" if n == 1 else f"{n} people you don't recognise"] if n else [])
        listing = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
        total = len(known) + n
        return f"{'There is one person' if total == 1 else f'There are {total} people'} in front of the camera: {listing}."

    def _identity_listener(self):
        sub = zmq.Context.instance().socket(zmq.SUB)
        sub.connect("tcp://127.0.0.1:5558")
        sub.subscribe(b"current_identity")
        while self.running:
            if not sub.poll(500):
                continue
            data = json.loads(sub.recv_multipart()[1])
            people, unknown = data.get("people", []), data.get("unknown", 0)
            if people == self.people and unknown == self.unknown_faces:
                continue
            arrived = [p for p in people if p not in self.people]
            self.people, self.unknown_faces = people, unknown
            self.identity = people[0] if people else "Unknown"
            log.info("people: %s", self.describe_people())
            to_greet = [p for p in arrived if time.time() - self.last_greeted.get(p, 0) > GREET_COOLDOWN]
            for p in to_greet:
                self.last_greeted[p] = time.time()
            if to_greet and not self.active:
                self.enable_conversation_mode(greeting=f"Hi {' and '.join(to_greet)}, how are you?")

    # ---- conversation loop --------------------------------------------------
    def _set(self, **kw):
        self.state.update(kw)

    def _conversation(self, greeting=None):
        carry = []  # mic audio captured while barging in
        try:
            if greeting:
                said, carry = self._speak(iter([greeting]))
                self.history.append({"role": "model", "parts": [{"text": said}]})
            while self.active and self.running:
                pcm = self._record(carry)
                carry = []
                if pcm is None:
                    break
                carry = self._respond(pcm)
        except Exception:
            log.exception("conversation failed")
            self._set(kaira_response_text="Sorry, something went wrong. Please try again.",
                      last_sentence_time=time.time())
        self.active = False
        self._set(listening_state='WAITING', in_conversation_mode=False, normalized_amplitude=0.0)

    def _record(self, frames):
        """Return one utterance as 16kHz PCM (starting with `frames`), or None if nobody spoke."""
        self._set(listening_state='LISTENING', display_text="Listening...", is_final_sentence=False,
                  kaira_response_text="")
        stream = self.audio.open(format=pyaudio.paInt16, channels=1, rate=MIC_RATE, input=True,
                                 frames_per_buffer=CHUNK)
        self.vad.reset()
        frames = list(frames)
        pre = deque(maxlen=PRE_ROLL)
        spoken, quiet, waited = len(frames) * CHUNK_S, 0.0, 0.0
        try:
            while self.active:
                data = stream.read(CHUNK, exception_on_overflow=False)
                is_speech = self.vad(data) > SPEECH_PROB
                self._set(normalized_amplitude=min(1.0, level(data) / 4000))
                if not frames:
                    if not is_speech:
                        pre.append(data)
                        waited += CHUNK_S
                        if waited > WAIT_FOR_SPEECH:
                            return None
                        continue
                    frames.extend(pre)
                frames.append(data)
                spoken += CHUNK_S
                quiet = 0.0 if is_speech else quiet + CHUNK_S
                if quiet > SILENCE_END or spoken > MAX_UTTERANCE:
                    return b"".join(frames)
            return None
        finally:
            stream.close()
            self._set(normalized_amplitude=0.0)

    def _transcribe(self, pcm: bytes) -> str:
        audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0
        segments, _ = self.stt.transcribe(audio, language="en", beam_size=1, initial_prompt=WHISPER_HINT,
                                          vad_filter=True)
        return " ".join(s.text.strip() for s in segments).strip()

    def _respond(self, pcm: bytes):
        self._set(listening_state='THINKING', display_text="...", is_final_sentence=True,
                  last_sentence_time=time.time())
        t0 = time.time()
        heard = self._transcribe(pcm)
        if not heard:
            self._set(display_text="", is_final_sentence=False)
            return []
        self._set(display_text=heard, last_sentence_time=time.time())
        log.info("stt %.1fs heard=%r (%s)", time.time() - t0, heard, self.describe_people())
        if "stop kaira" in heard.lower():
            self.active = False
            return []
        turns = self.history + [{"role": "user", "parts": [{"text": heard}]}]
        self.t_asked = time.time()
        said, carry = self._speak(sentences(gemini_stream(turns, f"{SYSTEM}\n\nCAMERA: {self.describe_people()}")))
        self.history = (turns + [{"role": "model", "parts": [{"text": said}]}])[-MAX_HISTORY * 2:]
        return carry

    def _synth(self, text: str):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            self.tts.synthesize_wav(text, w)
        buf.seek(0)
        with wave.open(buf) as w:
            return w.getframerate(), w.readframes(w.getnframes())

    def _speak(self, sentence_iter):
        """Speak sentences as they arrive, listening for barge-in.

        Returns (text actually spoken, mic chunks captured if interrupted else []).
        A producer thread pulls the next sentence and synthesises it while the current one plays.
        """
        ready = queue.Queue()  # answers are 1-3 sentences, so synthesising ahead is cheap
        stop = threading.Event()

        def produce():
            try:
                for s in sentence_iter:
                    if stop.is_set():
                        return
                    ready.put((s, *self._synth(s)))
            except Exception as e:
                log.error("answer failed: %s", e)
                ready.put(("Sorry, I couldn't reach my brain just now.",
                           *self._synth("Sorry, I couldn't reach my brain just now.")))
            finally:
                ready.put(None)

        threading.Thread(target=produce, daemon=True).start()
        mic = self.audio.open(format=pyaudio.paInt16, channels=1, rate=MIC_RATE, input=True,
                              frames_per_buffer=CHUNK)
        self.vad.reset()
        out, out_rate, spoken, loud, first = None, None, [], [], True
        try:
            while (item := ready.get()) is not None:
                text, rate, pcm = item
                if first and hasattr(self, "t_asked"):
                    log.info("first sentence ready %.1fs after the question", time.time() - self.t_asked)
                first = False
                if out is None or rate != out_rate:
                    if out:
                        out.close()
                    out, out_rate = self.audio.open(format=pyaudio.paInt16, channels=1, rate=rate, output=True), rate
                spoken.append(text)
                self._set(listening_state='SPEAKING', is_kaira_speaking=True, display_text="",
                          kaira_response_text=" ".join(spoken), is_final_sentence=False)
                step = rate // 10 * 2  # 100ms of output
                for i in range(0, len(pcm), step):
                    if not self.active:
                        stop.set()
                        return " ".join(spoken), []
                    chunk = pcm[i:i + step]
                    self._set(normalized_amplitude=min(1.0, level(chunk) / 6000))
                    out.write(chunk)
                    while mic.get_read_available() >= CHUNK:
                        data = mic.read(CHUNK, exception_on_overflow=False)
                        if self.vad(data) > SPEECH_PROB and level(data) > BARGE_IN_LEVEL:
                            loud.append(data)
                        else:
                            loud = []
                        if len(loud) >= BARGE_IN_CHUNKS:
                            log.info("barge-in: KAIRA interrupted")
                            stop.set()
                            spoken[-1] += " -"
                            return " ".join(spoken), loud
            if out:
                out.stop_stream()  # let buffered audio finish
            log.info("said=%r", " ".join(spoken))
            return " ".join(spoken), []
        finally:
            if out:
                out.close()
            mic.close()
            self._set(is_kaira_speaking=False, normalized_amplitude=0.0, last_sentence_time=time.time())
