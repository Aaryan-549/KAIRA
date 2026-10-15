"""KAIRA voice loop: mic -> Gemini (hears + answers in one call) -> Gemini TTS -> speaker.

The UI reads `state` via get_state() and calls enable_conversation_mode / start_recording /
stop_recording. Who is in front of the camera arrives from camera.py on ZMQ :5558.
"""
import base64
import io
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

import numpy as np
import pyaudio
import zmq
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s core: %(message)s")
log = logging.getLogger("core")

load_dotenv(Path(__file__).parent / ".env")
API_KEY = os.environ.get("GEMINI_API_KEY", "")
CHAT_MODEL = os.environ.get("KAIRA_CHAT_MODEL", "gemini-2.5-flash")
TTS_MODEL = os.environ.get("KAIRA_TTS_MODEL", "gemini-2.5-flash-preview-tts")
VOICE = os.environ.get("KAIRA_VOICE", "Kore")
API = "https://generativelanguage.googleapis.com/v1beta/models"

MIC_RATE, TTS_RATE, CHUNK = 16000, 24000, 1024
SILENCE_END = 0.8      # seconds of quiet that end an utterance
MAX_UTTERANCE = 12.0   # seconds
WAIT_FOR_SPEECH = 10.0 # seconds of nobody talking before conversation mode ends
MAX_HISTORY = 6        # turns remembered per person
GREET_COOLDOWN = 300   # seconds before the same person is greeted again

KNOWLEDGE = "\n\n".join(p.read_text() for p in sorted((Path(__file__).parent / "knowledge").glob("*.md")))
SYSTEM = f"""You are KAIRA, a warm, friendly robot assistant built by students at Thapar Institute \
of Engineering and Technology. You are speaking out loud to a visitor.
- Answer from the KNOWLEDGE below. If it does not cover the question, say so briefly and offer \
what you can talk about. Never invent facts about people.
- Keep answers to one to three short spoken sentences. No lists, markdown or emoji.
- If you are told who the visitor is, greet and address them by name.

KNOWLEDGE:
{KNOWLEDGE}"""

REPLY_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "heard": {"type": "STRING", "description": "Exact transcript of the speech in the audio clip only; empty if the clip has no clear speech."},
        "answer": {"type": "STRING", "description": "KAIRA's spoken reply; empty if no speech."},
    },
    "required": ["heard", "answer"],
}


def gemini(model, body, timeout=60):
    req = urllib.request.Request(
        f"{API}/{model}:generateContent", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": API_KEY})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())["candidates"][0]["content"]["parts"][0]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Gemini {model} HTTP {e.code}: {e.read()[:300]!r}") from None


def to_wav(pcm: bytes, rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)
    return buf.getvalue()


def level(chunk: bytes) -> float:
    return float(np.sqrt(np.mean(np.frombuffer(chunk, np.int16).astype(np.float32) ** 2)))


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
        self.identity = "Unknown"
        self.history = {}          # identity -> list of Gemini "contents" turns
        self.active = False        # conversation loop running
        self.running = False
        self.noise_floor = 300.0
        self.last_greeted = {}     # identity -> time

    # ---- API used by the UI -------------------------------------------------
    def get_state(self):
        return self.state.copy()

    def enable_conversation_mode(self, greeting=None):
        if self.active:
            return
        self.active = True
        self.state['in_conversation_mode'] = True
        threading.Thread(target=self._conversation, args=(greeting,), daemon=True).start()

    def start_recording(self):
        self.enable_conversation_mode()

    def stop_recording(self, new_state='WAITING'):
        self.active = False

    def start(self):
        self.running = True
        threading.Thread(target=self._identity_listener, daemon=True).start()
        log.info("ready (chat=%s, tts=%s)", CHAT_MODEL, TTS_MODEL)

    def stop(self):
        self.running = self.active = False
        time.sleep(0.2)
        self.audio.terminate()

    # ---- internals ----------------------------------------------------------
    def _set(self, **kw):
        self.state.update(kw)

    def _identity_listener(self):
        sub = zmq.Context.instance().socket(zmq.SUB)
        sub.connect("tcp://127.0.0.1:5558")
        sub.subscribe(b"current_identity")
        while self.running:
            if sub.poll(500):
                name = json.loads(sub.recv_multipart()[1]).get("identity", "Unknown")
                if name != self.identity:
                    log.info("identity: %s", name)
                    self.identity = name
                    if name != "Unknown" and time.time() - self.last_greeted.get(name, 0) > GREET_COOLDOWN:
                        self.last_greeted[name] = time.time()
                        self.enable_conversation_mode(greeting=f"Hi {name}, how are you?")

    def _conversation(self, greeting=None):
        try:
            if greeting:
                self._say(greeting)
                self.history[self.identity] = self.history.get(self.identity, []) + [
                    {"role": "model", "parts": [{"text": greeting}]}]
            while self.active and self.running:
                pcm = self._record()
                if pcm is None:
                    break
                self._respond(pcm)
        except Exception:
            log.exception("conversation failed")
            self._set(kaira_response_text="Sorry, something went wrong. Please try again.",
                      last_sentence_time=time.time())
        self.active = False
        self._set(listening_state='WAITING', in_conversation_mode=False, normalized_amplitude=0.0)

    def _record(self):
        """Return one utterance as 16kHz PCM, or None if nobody spoke / stopped."""
        self._set(listening_state='LISTENING', display_text="Listening...", is_final_sentence=False,
                  kaira_response_text="")
        stream = self.audio.open(format=pyaudio.paInt16, channels=1, rate=MIC_RATE, input=True,
                                 frames_per_buffer=CHUNK)
        chunk_s = CHUNK / MIC_RATE
        frames, spoken, quiet, waited = [], 0.0, 0.0, 0.0
        try:
            while self.active:
                data = stream.read(CHUNK, exception_on_overflow=False)
                rms = level(data)
                threshold = max(500.0, self.noise_floor * 3)
                self._set(normalized_amplitude=min(1.0, rms / 4000))
                if not frames:
                    if rms < threshold:
                        # ponytail: simple energy VAD with a self-tuning noise floor
                        self.noise_floor = 0.95 * self.noise_floor + 0.05 * rms
                        waited += chunk_s
                        if waited > WAIT_FOR_SPEECH:
                            return None
                        continue
                frames.append(data)
                spoken += chunk_s
                quiet = quiet + chunk_s if rms < threshold else 0.0
                if quiet > SILENCE_END or spoken > MAX_UTTERANCE:
                    return b"".join(frames)
            return None
        finally:
            stream.close()
            self._set(normalized_amplitude=0.0)

    def _respond(self, pcm: bytes):
        self._set(listening_state='THINKING', display_text="...", is_final_sentence=True,
                  last_sentence_time=time.time())
        who = self.identity
        hint = f"The visitor in front of you is {who}." if who != "Unknown" else "You do not know who the visitor is."
        turns = self.history.get(who, [])
        # Only the audio goes in the user turn: text there was being "transcribed" when the clip was silent.
        user_turn = {"role": "user", "parts": [
            {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(to_wav(pcm, MIC_RATE)).decode()}},
        ]}
        t0 = time.time()
        part = gemini(CHAT_MODEL, {
            "systemInstruction": {"parts": [{"text": f"{SYSTEM}\n\n{hint}"}]},
            "contents": turns + [user_turn],
            "generationConfig": {"responseMimeType": "application/json", "responseSchema": REPLY_SCHEMA,
                                 "thinkingConfig": {"thinkingBudget": 0}},
        })
        reply = json.loads(part["text"])
        heard, answer = reply["heard"].strip(), reply["answer"].strip()
        log.info("%.1fs heard=%r answer=%r (visitor=%s)", time.time() - t0, heard, answer, who)
        if not heard:
            self._set(display_text="", is_final_sentence=False)
            return
        if "stop kaira" in heard.lower():
            self.active = False
            self._set(display_text="")
            return
        self._set(display_text=heard, last_sentence_time=time.time())
        self.history[who] = (turns + [{"role": "user", "parts": [{"text": heard}]},
                                      {"role": "model", "parts": [{"text": answer}]}])[-MAX_HISTORY * 2:]

        self._say(answer)

    def _say(self, text: str):
        audio = gemini(TTS_MODEL, {
            "contents": [{"parts": [{"text": text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}},
        })
        self._speak(text, base64.b64decode(audio["inlineData"]["data"]))

    def _speak(self, text: str, pcm: bytes):
        self._set(listening_state='SPEAKING', is_kaira_speaking=True, kaira_response_text=text,
                  display_text="", is_final_sentence=False)
        out = self.audio.open(format=pyaudio.paInt16, channels=1, rate=TTS_RATE, output=True)
        try:
            step = TTS_RATE // 10 * 2  # 100ms of 16-bit audio, so the mouth tracks the voice
            for i in range(0, len(pcm), step):
                chunk = pcm[i:i + step]
                self._set(normalized_amplitude=min(1.0, level(chunk) / 6000))
                out.write(chunk)
        finally:
            out.close()
            self._set(is_kaira_speaking=False, normalized_amplitude=0.0, last_sentence_time=time.time())
