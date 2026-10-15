"""KAIRA voice loop on the Gemini Live API: one WebSocket, mic streamed in, speech streamed out.

Gemini does voice detection, transcription and speech itself. Talking over KAIRA interrupts it
(barge-in): the server sends `interrupted` and queued playback is dropped.

The UI reads `state` via get_state() and calls enable_conversation_mode / start_recording /
stop_recording. Who is in front of the camera arrives from camera.py on ZMQ :5558.
"""
import asyncio
import base64
import json
import logging
import os
import queue
import threading
import time
from pathlib import Path

import numpy as np
import pyaudio
import websockets
import zmq
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s core: %(message)s")
log = logging.getLogger("core")

load_dotenv(Path(__file__).parent / ".env")
API_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL = os.environ.get("KAIRA_LIVE_MODEL", "gemini-3.1-flash-live-preview")
VOICE = os.environ.get("KAIRA_VOICE", "Kore")
URL = "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"

MIC_RATE, OUT_RATE, CHUNK = 16000, 24000, 1600   # 100ms mic chunks
OUT_PIECE = OUT_RATE // 10 * 2                   # 100ms of 16-bit output: fast interrupt, mouth sync
IDLE_TIMEOUT = 30.0     # seconds with nobody talking before the session closes
GREET_COOLDOWN = 300    # seconds before the same person is greeted again
# While KAIRA speaks, mic audio quieter than this is sent as silence so KAIRA's own voice from
# the speakers doesn't interrupt it. Speak louder than this to barge in. Lower it with headphones.
BARGE_IN_LEVEL = float(os.environ.get("KAIRA_BARGE_IN_LEVEL", "4000"))
ECHO_TAIL = 0.6        # seconds the gate stays on after playback (speaker buffer + room echo)

KNOWLEDGE = "\n\n".join(p.read_text() for p in sorted((Path(__file__).parent / "knowledge").glob("*.md")))
SYSTEM = f"""You are KAIRA, a warm, friendly robot assistant built by students at Thapar Institute \
of Engineering and Technology. You are speaking out loud with a visitor.
- Answer from the KNOWLEDGE below. If it does not cover the question, say so briefly and offer \
what you can talk about. Never invent facts about people.
- Keep answers to one to three short spoken sentences.
- You will receive notes in square brackets about who is in front of the camera. Use them to \
address people by name; never read the notes aloud.

KNOWLEDGE:
{KNOWLEDGE}"""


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
        self.last_greeted = {}
        self.active = False
        self.running = False
        self.playback = queue.Queue()
        self.loop = asyncio.new_event_loop()
        self.outbox = None          # asyncio.Queue of JSON messages for the open session
        self.last_activity = 0.0
        self.last_played = 0.0

    # ---- API used by the UI -------------------------------------------------
    def get_state(self):
        return self.state.copy()

    def enable_conversation_mode(self, greeting=None):
        if self.active:
            if greeting:
                self._send_text(greeting, respond=True)
            return
        self.active = True
        self._set(in_conversation_mode=True)
        asyncio.run_coroutine_threadsafe(self._session(greeting), self.loop)

    def start_recording(self):
        self.enable_conversation_mode()

    def stop_recording(self, new_state='WAITING'):
        self.active = False

    def start(self):
        self.running = True
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        threading.Thread(target=self._identity_listener, daemon=True).start()
        threading.Thread(target=self._player, daemon=True).start()
        log.info("ready (model=%s)", MODEL)

    def stop(self):
        self.running = self.active = False
        time.sleep(0.3)
        self.audio.terminate()

    # ---- internals ----------------------------------------------------------
    def _set(self, **kw):
        self.state.update(kw)

    def _send_text(self, text, respond):
        if self.outbox:
            msg = {"clientContent": {"turns": [{"role": "user", "parts": [{"text": text}]}], "turnComplete": respond}}
            self.loop.call_soon_threadsafe(self.outbox.put_nowait, msg)

    def _identity_listener(self):
        sub = zmq.Context.instance().socket(zmq.SUB)
        sub.connect("tcp://127.0.0.1:5558")
        sub.subscribe(b"current_identity")
        while self.running:
            if not sub.poll(500):
                continue
            name = json.loads(sub.recv_multipart()[1]).get("identity", "Unknown")
            if name == self.identity:
                continue
            log.info("identity: %s", name)
            self.identity = name
            if name == "Unknown":
                continue
            if time.time() - self.last_greeted.get(name, 0) > GREET_COOLDOWN:
                self.last_greeted[name] = time.time()
                self.enable_conversation_mode(
                    greeting=f"[{name} has just walked up to you. Greet them by saying exactly: Hi {name}, how are you?]")
            else:
                self._send_text(f"[The person in front of you is now {name}.]", respond=False)

    def _player(self):
        out = self.audio.open(format=pyaudio.paInt16, channels=1, rate=OUT_RATE, output=True)
        while self.running:
            try:
                chunk = self.playback.get(timeout=0.2)
            except queue.Empty:
                if self.state['is_kaira_speaking']:
                    self._set(is_kaira_speaking=False, normalized_amplitude=0.0, last_sentence_time=time.time(),
                              listening_state='LISTENING' if self.active else 'WAITING')
                continue
            self._set(is_kaira_speaking=True, listening_state='SPEAKING',
                      normalized_amplitude=min(1.0, level(chunk) / 6000))
            out.write(chunk)
            self.last_played = time.time()
        out.close()

    def _interrupt(self):
        while True:
            try:
                self.playback.get_nowait()
            except queue.Empty:
                return

    async def _session(self, greeting):
        self.outbox = asyncio.Queue()
        try:
            async with websockets.connect(URL, additional_headers={"x-goog-api-key": API_KEY},
                                          max_size=None) as ws:
                await ws.send(json.dumps({"setup": {
                    "model": f"models/{MODEL}",
                    "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
                        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}},
                    "systemInstruction": {"parts": [{"text": SYSTEM}]},
                    "inputAudioTranscription": {}, "outputAudioTranscription": {},
                    "contextWindowCompression": {"slidingWindow": {}},
                }}))
                await ws.recv()  # setupComplete
                log.info("live session open")
                self._set(listening_state='LISTENING', display_text="Listening...", kaira_response_text="")
                if greeting:
                    self._send_text(greeting, respond=True)
                elif self.identity != "Unknown":
                    self._send_text(f"[The person in front of you is {self.identity}.]", respond=False)
                self.last_activity = time.time()
                tasks = [asyncio.create_task(c) for c in (self._mic(), self._sender(ws), self._receiver(ws))]
                await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for t in tasks:
                    t.cancel()
        except Exception as e:
            if self.active:
                log.error("live session failed: %r", e)
                self._set(kaira_response_text="Sorry, I lost my connection. Please try again.",
                          last_sentence_time=time.time())
        finally:
            self.active = False
            self.outbox = None
            self._set(in_conversation_mode=False, normalized_amplitude=0.0,
                      listening_state='SPEAKING' if self.state['is_kaira_speaking'] else 'WAITING')
            log.info("live session closed")

    async def _mic(self):
        stream = self.audio.open(format=pyaudio.paInt16, channels=1, rate=MIC_RATE, input=True,
                                 frames_per_buffer=CHUNK)
        silence = bytes(CHUNK * 2)
        try:
            while self.active and self.running:
                data = await asyncio.to_thread(stream.read, CHUNK, exception_on_overflow=False)
                rms = level(data)
                echo_possible = self.state['is_kaira_speaking'] or time.time() - self.last_played < ECHO_TAIL
                if not echo_possible:
                    self._set(normalized_amplitude=min(1.0, rms / 4000))
                elif rms < BARGE_IN_LEVEL:
                    # ponytail: level gate instead of echo cancellation; headphones or OS AEC do better
                    data = silence
                await self.outbox.put({"realtimeInput": {"audio": {
                    "data": base64.b64encode(data).decode(), "mimeType": f"audio/pcm;rate={MIC_RATE}"}}})
                if time.time() - self.last_activity > IDLE_TIMEOUT and not self.state['is_kaira_speaking']:
                    log.info("idle, closing session")
                    return
        finally:
            stream.close()

    async def _sender(self, ws):
        while True:
            await ws.send(json.dumps(await self.outbox.get()))

    async def _receiver(self, ws):
        heard, said = "", ""
        async for raw in ws:
            sc = json.loads(raw).get("serverContent")
            if not sc:
                continue
            self.last_activity = time.time()
            if sc.get("interrupted"):
                log.info("barge-in: KAIRA interrupted")
                self._interrupt()
            if "inputTranscription" in sc:
                if said:  # first words of a new user turn
                    heard, said = "", ""
                heard += sc["inputTranscription"].get("text", "")
                self._set(display_text=heard.strip(), is_final_sentence=True, kaira_response_text="",
                          last_sentence_time=time.time())
            for part in sc.get("modelTurn", {}).get("parts", []):
                if "inlineData" in part:
                    pcm = base64.b64decode(part["inlineData"]["data"])
                    for i in range(0, len(pcm), OUT_PIECE):
                        self.playback.put(pcm[i:i + OUT_PIECE])
            if "outputTranscription" in sc:
                said += sc["outputTranscription"].get("text", "")
                self._set(kaira_response_text=said.strip(), display_text="", last_sentence_time=time.time())
            if sc.get("turnComplete"):
                if heard or said:
                    log.info("heard=%r said=%r (visitor=%s)", heard.strip(), said.strip(), self.identity)
                if "stop kaira" in heard.lower():
                    return
