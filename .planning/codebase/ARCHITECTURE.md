<!-- refreshed: 2026-08-12 -->
# Architecture

**Analysis Date:** 2026-08-12

## System Overview

KAIRA is **not** a client/server web app — it is a constellation of independent Python OS processes running on one kiosk machine, wired together with **ZeroMQ (ZMQ)** pub/sub and push/pull sockets, ad-hoc **WebRTC** peer connections (video and audio/data), and one raw **TCP** socket to an external Jetson Nano robot. There is no shared web framework, no database, and no HTTP REST API layer between KAIRA's own components (the two `aiohttp` servers that do exist, `serve_camera.py` and `liveapi.py`, expose exactly one endpoint each: `POST /offer` for WebRTC SDP signaling).

```text
┌───────────────────────────┐        WebRTC video        ┌──────────────────────────────┐
│  serve_camera.py           │ ─────────────────────────▶ │  camera_recv.py               │
│  (aiohttp :9000, OpenCV     │                             │  (WebRTC client)               │
│   webcam capture)           │                             │  republishes frames on ZMQ    │
└───────────────────────────┘                             │  PUB tcp://127.0.0.1:5555      │
                                                             │  topic "camera_0"              │
                                                             └───────────────┬────────────────┘
                                                                             │ ZMQ SUB "camera_0"
                                        ┌────────────────────────────────────┼───────────────────────────────┐
                                        ▼                                    ▼                                ▼
                          ┌─────────────────────────┐      ┌───────────────────────────┐    ┌───────────────────────────┐
                          │ face_reco/cv.py          │      │ camera_service/demo.py     │    │ kaira_ui.py (camera page)  │
                          │ dlib face recognition     │      │ Photo-booth subprocess      │    │ live preview               │
                          │ ZMQ PUB 5558 "current_    │      │ launched by kaira_ui.py     │    └───────────────────────────┘
                          │ identity"                 │      └───────────────────────────┘
                          └────────────┬──────────────┘
                                       │ ZMQ SUB 5558
                                       ▼
┌────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│  liveapi.py  (aiohttp :8082, Gemini Live API bridge)                                                          │
│  - ZMQ PULL 5557 "prompt" (from kaira_core.py)                                                                │
│  - RAG lookup: retrieval.py + RAG/embeddings.npy + RAG/chunks.npy (built from documents/*.md)                 │
│  - Per-person conversation_history.json                                                                       │
│  - Streams Gemini audio back over WebRTC DataChannel; ZMQ PUB 5556 "ai_transcription" (chunk/final)            │
└───────────────────────────────────────┬──────────────────────────────────────────────────────────────────────┘
                                          │ WebRTC DataChannel (audio bytes) + ZMQ SUB 5556
                                          ▼
┌────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│  main.py → kaira_core.py (KAIRACore) + kaira_ui.py (KAIRAUI)          [single OS process]                    │
│  - PyAudio mic capture → stt_processor.py (RealtimeSTT) → full sentence → ZMQ PUSH 5557 to liveapi.py         │
│  - webrtc_client.py connects to liveapi.py's /offer, receives Gemini audio via DataChannel → playback queue   │
│  - Shared `self.state` dict (thread-locked) drives the pygame UI's face/mouth/caption animation               │
│  - Subprocess-launches camera_service/demo.py (photo booth) and tracking_service2_fixed.py (robot tracking)   │
└────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
                                          │ subprocess + raw TCP handshake (tracking_config.py)
                                          ▼
┌───────────────────────────────────────┐
│  tracking_service2_fixed.py            │
│  FastAPI :8003, dlib person tracking,  │
│  sends FORWARD/BACKWARD/TURN_* over    │
│  raw TCP to Jetson Nano (192.168.10.2) │
└───────────────────────────────────────┘
```

## Component Responsibilities

| Component | Responsibility | File |
|-----------|----------------|------|
| Process supervisor (preferred) | Starts sequential + parallel services, restarts crashed ones, forwards logs to Telegram | `supervisor.py` |
| Process launcher (legacy/manual) | Opens each service in its own terminal window, interactive confirmation | `launch_kaira.py` |
| Camera capture server | Opens OpenCV `VideoCapture`, serves frames as a WebRTC video track | `serve_camera.py` |
| Camera frame fan-out | WebRTC client that pulls frames and republishes them on ZMQ PUB so multiple consumers can subscribe | `camera_recv.py` |
| Face recognition | dlib face detection/encoding against `face_reco/images/<Name>/*.jpg`; publishes current identity | `face_reco/cv.py`, `face_reco/facereco.py` |
| Conversational AI bridge | Signals WebRTC audio, builds system prompt (identity + history + RAG), calls Gemini Live API, streams audio + transcript back | `liveapi.py` |
| RAG retrieval | Embeds query, cosine-scores against precomputed chunk embeddings, reranks with a cross-encoder | `retrieval.py`, `RAG/embeddings.npy`, `RAG/chunks.npy` |
| RAG corpus builder (offline) | Chunks `documents/*.md`, encodes with `BAAI/bge-small-en-v1.5`, writes `.npy` files consumed by `retrieval.py` | `embedding_script.py` |
| Voice capture + STT | Captures mic audio via PyAudio, feeds `RealtimeSTT`, emits full-sentence callbacks | `kaira_core.py`, `stt_processor.py` |
| Outbound WebRTC audio client | Connects to `liveapi.py`'s signaling endpoint, receives Gemini's spoken response over a DataChannel | `webrtc_client.py` |
| Core state machine | Owns conversation-mode/listening-state machine, timers, and the thread-safe `state` dict polled by the UI | `kaira_core.py` |
| Pygame UI (kiosk) | Fullscreen animated face, dashboard, camera page, embedded website viewer (Qt), team gallery, launches subprocesses | `kaira_ui.py` |
| Photo booth | Standalone pygame app: countdown capture, frame/signature compositing, QR code linking to a Drive-hosted photo | `camera_service/demo.py` |
| Photo booth (superseded duplicate) | Earlier standalone version of the photo booth; not imported by any other module | `camera_service/final2.py` |
| Drive/Sheets provisioning (offline/manual) | One-off scripts to pre-create Drive folders and upload signed photos | `camera_service/drive.py`, `camera_service/upload_files.py` |
| Robot tracking | FastAPI service; dlib person detection + closest-person tracking; issues movement commands to Jetson Nano over TCP | `tracking_service2_fixed.py`, `tracking_config.py` |

## Pattern Overview

**Overall:** Multi-process, message-bus architecture ("microservices" in the README's terminology, but the "services" are Python scripts, not deployable units — no containers, no service discovery, hard-coded `tcp://127.0.0.1:PORT` addresses).

**Key Characteristics:**
- No shared web framework or ORM; each process is a standalone script with its own `if __name__ == "__main__":` entry point.
- Inter-process communication is almost entirely ZMQ PUB/SUB (frames, identity, transcription) or PUSH/PULL (prompts), all bound to `127.0.0.1` — single-machine only.
- Two long-lived WebRTC peer connections exist: one for video (camera → subscribers) and one for audio (KAIRA's UI process ↔ Gemini bridge). Both use the same minimal `aiohttp` `/offer` signaling pattern.
- The UI process (`main.py`) is itself an orchestrator: it owns the audio/STT loop (`KAIRACore`) and spawns two further subprocesses at runtime (photo booth, tracking service) via `subprocess.Popen`.
- No formal service registry — startup order and readiness are approximated with fixed `time.sleep()` delays in `supervisor.py` (`delay` field per sequential service).
- Global mutable module-level state is used heavily (`liveapi.py`'s `g_current_person_state`, `g_conversation_history`, `active_data_channel`; `kaira_core.py`'s `self.state` dict) instead of a proper state store.

## Layers

**Ingestion (video):**
- Purpose: get camera frames off the physical webcam and onto the ZMQ bus.
- Location: `serve_camera.py` (capture + WebRTC serve), `camera_recv.py` (WebRTC client + ZMQ publish)
- Contains: OpenCV `VideoCapture` threads, `aiortc` peer connections
- Depends on: physical camera hardware, `aiortc`, `av`
- Used by: `face_reco/cv.py`, `camera_service/demo.py`, `kaira_ui.py` camera page

**Perception:**
- Purpose: turn raw video into semantic signals (identity)
- Location: `face_reco/cv.py`, `face_reco/facereco.py`
- Contains: dlib face detector/encoder, in-memory `known_faces` dict loaded once at import time from `face_reco/images/`
- Depends on: ZMQ SUB "camera_0" (5555), `dlib` model files expected at `face_reco/models/*.dat` (not present in repo — must be provisioned separately)
- Used by: `liveapi.py` (identity_subscriber_worker)

**Conversation / AI bridge:**
- Purpose: turn user speech-to-text into a Gemini Live API session, enrich it with identity + RAG context + history, stream the spoken response back
- Location: `liveapi.py`
- Contains: `aiohttp` signaling server, ZMQ PULL/PUB workers, Gemini `client.aio.live.connect` session management, JSON-file conversation history
- Depends on: `google-genai` SDK, `sentence_transformers`, `RAG/*.npy`, `retrieval.py`
- Used by: `kaira_core.py` (via ZMQ PUSH 5557 and WebRTC DataChannel)

**Core client runtime:**
- Purpose: capture the user's voice, drive STT, maintain conversation state, play back AI audio
- Location: `kaira_core.py`, `stt_processor.py`, `webrtc_client.py`
- Contains: `PyAudio` streams, `RealtimeSTT` wrapper, ZMQ SUB/PUSH sockets, threaded workers, a thread-locked `state` dict
- Depends on: `liveapi.py` being reachable at `127.0.0.1:8082`/`5556`/`5557`
- Used by: `kaira_ui.py` (polls `core.get_state()`; calls `core.start_recording()` / `enable_conversation_mode()`)

**Presentation (kiosk UI):**
- Purpose: fullscreen pygame interface — animated talking face, dashboard, camera/photo-booth launcher, embedded website viewer, team gallery
- Location: `kaira_ui.py`
- Contains: pygame rendering loop, optional `PyQt6` `QWebEngineView` offscreen renderer for the "about" website, subprocess launch/teardown logic for the photo booth and tracking service
- Depends on: `KAIRACore` instance passed in by `main.py`; `camera_service.demo.zmq_frame_receiver` (imported directly as a function, not just spawned as a subprocess)
- Used by: `main.py` (top-level entry point)

**Companion subsystems (independently launched, loosely coupled):**
- Photo booth: `camera_service/demo.py` — own ZMQ SUB, own pygame window, own Drive/QR workflow; launched as a subprocess by `kaira_ui.py` and can also run standalone.
- Robot tracking: `tracking_service2_fixed.py` — own FastAPI app on port 8003, own dlib tracker; launched as a subprocess by `kaira_ui.py` after a raw TCP handshake (`tracking_config.send_yes_handshake`) with the Jetson Nano.

## Data Flow

### Primary Conversation Path

1. User speaks near the mic; `kaira_core.py`'s `audio_input_callback` (`kaira_core.py:167`) feeds raw PCM into `STTProcessor.feed_audio` (`stt_processor.py:80`).
2. `RealtimeSTT` detects a full sentence; `STTProcessor._processing_loop` (`stt_processor.py:39`) invokes the `on_full_sentence_text` callback, which is `KAIRACore._on_stt_full_sentence` (`kaira_core.py:335`), queuing the text.
3. `KAIRACore._process_stt_results` (`kaira_core.py:267`) dequeues it, updates `self.state` (listening_state → `THINKING`), and sends `{"prompt": ..., "timestamp": ...}` over ZMQ PUSH to `tcp://127.0.0.1:5557` (`kaira_core.py:314`).
4. `liveapi.py`'s `prompt_receiver_worker` (`liveapi.py:205`) receives it on the matching ZMQ PULL socket, looks up the current recognized identity (`get_current_person`, `liveapi.py:159`) and conversation history, runs RAG lookup (`load_context_files`, `liveapi.py:181`), and schedules `run_gemini_session` (`liveapi.py:263`) on the asyncio loop.
5. `run_gemini_session` opens a Gemini Live API session and streams the response; `stream_gemini_audio` (`liveapi.py:302`) writes raw audio bytes onto the active WebRTC DataChannel (opened earlier by `kaira_core.py`'s `WebRTCClient`) and publishes transcription chunks over ZMQ PUB `tcp://127.0.0.1:5556` (topic `ai_transcription`).
6. `kaira_core.py`'s `_transcription_subscriber_worker` (`kaira_core.py:110`) receives the chunks, updates `self.state['kaira_response_text']` and `listening_state`; `webrtc_client.py`'s DataChannel `on_message` handler (`webrtc_client.py:66`) pushes raw audio bytes into `audio_playback_queue`, which `_audio_playback_worker` (`kaira_core.py:83`) writes to a PyAudio output stream.
7. `kaira_ui.py`'s render loop calls `self.core.get_state()` every frame (`kaira_ui.py:240`) to drive mouth-shape animation and caption text — the UI never talks to `liveapi.py` directly.

### Video / Identity Path

1. `serve_camera.py` captures webcam frames via OpenCV in a background thread and serves them over a WebRTC video track on port 9000.
2. `camera_recv.py` connects as a WebRTC client, receives frames, and republishes each one on ZMQ PUB `tcp://127.0.0.1:5555` topic `camera_0` (`camera_recv.py:21`).
3. `face_reco/cv.py` subscribes to `camera_0`, runs `process_identity_from_frame` (`face_reco/facereco.py:57`) in a worker thread, and after a debounce window (`CONFIRM_NEW_FRAMES`/`CONFIRM_LOST_FRAMES`) publishes identity changes on ZMQ PUB `tcp://127.0.0.1:5558` topic `current_identity` (`face_reco/cv.py:74`).
4. `liveapi.py`'s `identity_subscriber_worker` (`liveapi.py:130`) updates the module-level `g_current_person_state`, which is read on the next prompt.
5. `camera_service/demo.py` and `kaira_ui.py`'s camera page also subscribe independently to `camera_0` for live preview / photo capture — they do not go through `face_reco`.

**State Management:**
- `kaira_core.py` keeps one thread-locked dict (`self.state`) as the single source of truth for the UI; the UI reads a cached copy at most once per 16ms (`get_state`, `kaira_core.py:387`) to avoid lock contention on the render thread.
- `liveapi.py` keeps conversation history per recognized identity in a module-level dict (`g_conversation_history`) persisted to `conversation_history.json` after every turn (`update_history`, `liveapi.py:112`); unrecognized ("Unknown") users get a separate short rolling buffer (`g_unknown_history`) that is never persisted.
- No database is used anywhere in the system.

## Key Abstractions

**ZMQ topic bus:**
- Purpose: decouple producers/consumers across processes without a broker
- Examples: `camera_recv.py` (PUB `camera_0`), `face_reco/cv.py` (PUB `current_identity`), `liveapi.py` (PUB `ai_transcription`, PULL prompts)
- Pattern: every socket URL and topic name is a hard-coded string constant duplicated across files (e.g. `"tcp://127.0.0.1:5555"` appears in `camera_recv.py`, `face_reco/cv.py`, `camera_service/demo.py`, `camera_service/final2.py`) — there is no shared constants module.

**WebRTC signaling handshake:**
- Purpose: minimal `POST /offer` → SDP answer pattern reused for both video and audio channels
- Examples: `serve_camera.py:offer`, `liveapi.py:offer`
- Pattern: each server keeps a module-level `set()` of active `RTCPeerConnection`s and tears them down on `iceconnectionstatechange`.

**Threaded worker + daemon thread:**
- Purpose: every component runs its blocking I/O (ZMQ recv, PyAudio, RealtimeSTT) on a dedicated `daemon=True` thread while the "main" coroutine/loop stays responsive
- Examples: `KAIRACore.__init__` starts 4 daemon threads (`kaira_core.py:62-79`); `WebRTCClient` runs its own asyncio event loop in a thread (`webrtc_client.py:21`)

## Entry Points

**`main.py`:**
- Location: `main.py`
- Triggers: run directly (`uv run main.py`, or via `supervisor.py`/`launch_kaira.py`)
- Responsibilities: construct `KAIRACore`, construct `KAIRAUI(core)`, call `core.start()` then block on `ui.run()`; guarantees `core.stop()`/`ui.cleanup()` on exit

**`supervisor.py`:**
- Location: `supervisor.py`
- Triggers: run directly; the intended single command to bring up the whole system on Linux/Mac
- Responsibilities: starts `serve_camera.py` → `camera_recv.py` → `face_reco/cv.py` sequentially (with delays), then `liveapi.py` and `main.py` in parallel; restarts crashed parallel services; forwards buffered logs to Telegram if `BOT_TOKEN`/`CHAT_ID` are set in `.env`

**`launch_kaira.py`:**
- Location: `launch_kaira.py`
- Triggers: run directly; legacy/manual alternative to `supervisor.py`
- Responsibilities: opens each service (`serve_camera.py`, `camera_recv.py`, `face_recognition_service.py` [note: this filename no longer exists — see Anti-Patterns], `liveapi.py`, `main.py`) in its own OS terminal window; Windows- and Unix-specific launch paths

**`liveapi.py` (standalone):**
- Location: `liveapi.py`
- Triggers: started as a subprocess by `supervisor.py`, or run directly for local testing of the Gemini bridge
- Responsibilities: `aiohttp` app with `/offer` route; background ZMQ threads

**`camera_service/demo.py` (standalone or subprocess):**
- Location: `camera_service/demo.py`
- Triggers: `python camera_service/demo.py` directly, or spawned via `subprocess.Popen` from `kaira_ui.py:launch_camera_service` (`kaira_ui.py:817`)
- Responsibilities: full photo-booth pygame loop

**`tracking_service2_fixed.py` (subprocess only in practice):**
- Location: `tracking_service2_fixed.py`
- Triggers: spawned via `subprocess.Popen` from `kaira_ui.py:toggle_tracking_service` (`kaira_ui.py:883`), after `tracking_config.send_yes_handshake` succeeds
- Responsibilities: FastAPI app on port 8003 exposing tracking status; opens its own raw TCP socket to the Jetson Nano at import time (`tracking_service2_fixed.py:28`)

## Architectural Constraints

- **Threading:** every process mixes `threading.Thread(daemon=True)` workers with either a pygame render loop, an `asyncio` event loop, or both. `kaira_ui.py` additionally instantiates a `PyQt6` `QApplication` inside the pygame process for the embedded website viewer — three different event-loop paradigms coexist in one process (`main.py`'s process).
- **Global state:** `liveapi.py` uses several module-level globals with manual locks (`g_current_person_state` + `g_current_person_lock`, `g_conversation_history` + `g_conversation_history_lock`, `active_data_channel` with no lock at all — read via a busy-wait `while not active_data_channel: time.sleep(0.1)` at `liveapi.py:243`). `face_reco/cv.py` and `camera_service/demo.py`/`final2.py` similarly use module-level globals (`latest_frame`, `running`) guarded by a single `threading.Lock`.
- **Localhost-only IPC:** every ZMQ URL is hard-coded to `127.0.0.1`; the system cannot be split across machines without editing source in multiple files (`camera_recv.py`, `face_reco/cv.py`, `liveapi.py`, `kaira_core.py`, `camera_service/demo.py`, `camera_service/final2.py` all embed the same magic port numbers independently).
- **No dependency injection / no config module:** ports, model names (`gemini-2.0-flash-live-001`, `BAAI/bge-small-en-v1.5`), and file paths are defined as top-of-file constants in each script rather than centralized.
- **Fixed startup ordering via sleep:** `supervisor.py` assumes each sequential service is "ready" after a hard-coded delay (`delay: 5` for the camera server, `delay: 3` for the receiver and face-reco) rather than a readiness probe.
- **External model/asset dependencies not in the repo:** `face_reco/facereco.py` expects `face_reco/models/dlib_face_recognition_resnet_model_v1.dat` and `shape_predictor_68_face_landmarks.dat`, but no `face_reco/models/` directory exists in the tree — these must be provisioned out-of-band before `face_reco/cv.py` or `tracking_service2_fixed.py` can run.

## Anti-Patterns

### Stale/duplicated orchestration scripts referencing non-existent files

**What happens:** `launch_kaira.py` still lists `face_recognition_service.py` as a service to launch (`launch_kaira.py:27`), but that file only exists in `.trash/face_recognition_service.py` — the live implementation is `face_reco/cv.py`. `README.md` describes an entirely different, older architecture (`speaking_face.py`, `kaira_launcher.py`, `stt_service.py`, `simple_tts_service.py`, `llm_service.py` on ports 8001/8003/8004) that does not match any file currently in the repository root.
**Why it's wrong:** Running `launch_kaira.py` as documented will silently skip the face-recognition service (file-not-found warning, non-fatal), and any developer following `README.md` will look for services that no longer exist.
**Do this instead:** Treat `supervisor.py` as the source of truth for what actually runs (`sequential_services`/`parallel_services` lists at `supervisor.py:20-52`); update or remove `README.md` and `launch_kaira.py` to match.

### Duplicated ZMQ/photo-booth logic between `demo.py` and `final2.py`

**What happens:** `camera_service/final2.py` (841 lines) reimplements almost the entire photo-booth workflow found in `camera_service/demo.py` (945 lines) — same ZMQ receiver, same frame compositing, same signature pad, same QR flow — but is never imported by `kaira_ui.py` (`kaira_ui.py:28` imports `demo`, not `final2`).
**Why it's wrong:** Any bug fix or behavior change made in `demo.py` (the active file) will not propagate to `final2.py`, and a future maintainer editing `final2.py` believing it's live will waste effort.
**Do this instead:** Treat `camera_service/final2.py` as dead code (candidate for `.trash/`); if it contains a feature `demo.py` lacks, port that feature into `demo.py` and delete `final2.py`.

### Direct cross-module function import instead of process boundary

**What happens:** `kaira_ui.py` does `from camera_service import demo as cam_demo` and calls `cam_demo.zmq_frame_receiver` directly in its own thread (`kaira_ui.py:441-446`), even though the same `camera_service/demo.py` is also launched as a fully separate subprocess for the photo-booth flow (`kaira_ui.py:864`).
**Why it's wrong:** `camera_service/demo.py` module-level code (`pygame.init()`, screen-size detection at `camera_service/demo.py:16-20`) runs as a side effect of the `import` inside the main UI process, mixing the "library" and "standalone script" roles of the same file and making it unclear which pygame display context is authoritative at any given time.
**Do this instead:** Extract the ZMQ receiver (`zmq_frame_receiver`/`get_latest_frame`) into a small shared module with no top-level pygame side effects, imported by both `kaira_ui.py` and `camera_service/demo.py`.

## Error Handling

**Strategy:** Defensive `try/except Exception` around nearly every I/O call, logged via `print()` or the `logging` module (inconsistent per-file), with best-effort recovery (retry loops, silent `continue`) rather than propagation or a central error boundary. `main.py` has the only top-level catch-all (`except Exception as e: traceback.print_exc()`), and only for the main UI process — the other services (`liveapi.py`, `serve_camera.py`, `camera_recv.py`, `face_reco/cv.py`) have no top-level supervisor besides `supervisor.py`'s crash-and-restart loop.

**Patterns:**
- Reconnect-with-backoff for WebRTC: `webrtc_client.py:connect` retries every 3s on failure (`webrtc_client.py:104`).
- Busy-wait polling for cross-thread readiness: `liveapi.py:243` (`while not active_data_channel: time.sleep(0.1)`).
- Silence-injection to force finalization: `kaira_core.py:_on_recording_timeout`/`_on_conversation_timeout` feed synthetic silence bytes into the STT recorder to flush a pending partial transcript rather than calling an explicit "flush" API.
- Crash-and-restart at the process level: `supervisor.py`'s `main()` loop polls each parallel-service process every 5s and calls `start_service` again if it has exited (`supervisor.py:171-179`); sequential (required) services trigger a full shutdown on crash (`supervisor.py:165-170`).

## Cross-Cutting Concerns

**Logging:** Mixed — `logging.basicConfig` in `kaira_core.py`, `liveapi.py`, `stt_processor.py`, `webrtc_client.py`, but plain `print()` (often emoji-prefixed) in `main.py`, `serve_camera.py`, `camera_recv.py`, `face_reco/cv.py`, `kaira_ui.py`, `camera_service/demo.py`, `supervisor.py`. `supervisor.py` additionally tees all subprocess stdout into an in-memory buffer and forwards it to Telegram every 2 seconds (`supervisor.py:75-87`).

**Validation:** Minimal — most inputs (ZMQ JSON payloads, WebRTC SDP, mic audio) are trusted without schema validation; failures surface as caught exceptions logged and swallowed.

**Authentication:** None between local services (all ZMQ/WebRTC endpoints bind to `127.0.0.1` with no auth). External calls requiring credentials: `GENAI_API_KEY` for Gemini (`liveapi.py:30`, loaded via `dotenv`), and `BOT_TOKEN`/`CHAT_ID` for Telegram (`supervisor.py:15-16`). `camera_service/drive.py`/`upload_files.py` use Google OAuth/service-account credentials for Drive/Sheets access, entirely separate from the rest of the system.

---

*Architecture analysis: 2026-08-12*
