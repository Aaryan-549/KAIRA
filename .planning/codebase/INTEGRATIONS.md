# External Integrations

**Analysis Date:** 2026-08-12

## APIs & External Services

**AI / Conversational:**
- Google Gemini Live API - `liveapi.py`
  - SDK/Client: `google-genai` (`google.genai.Client`, `client.aio.live.connect(...)`)
  - Model: `gemini-2.0-flash-live-001`
  - Auth: `GENAI_API_KEY` env var (loaded via `python-dotenv`, `liveapi.py:29-33`) - process exits fatally if unset
  - Usage: bidirectional audio streaming session per user prompt; response audio is forwarded live over a WebRTC data channel (see `webrtc_client.py`), and output transcription text is published to internal ZMQ subscribers for UI display
  - System prompt / persona (`KAIRA_CONTEXT` in `liveapi.py:59-79`) is dynamically composed with: recognized-person identity, per-user conversation history, and RAG-retrieved document context

**Speech-to-Text (local, no external API):**
- `RealtimeSTT` (wraps `faster-whisper`, model `small.en`) - `stt_processor.py`
  - Fully local/offline transcription, no network calls
  - Fed raw PCM audio chunks pushed from `kaira_core.py`'s microphone callback

**Messaging / Notifications:**
- Telegram Bot API - `supervisor.py`
  - Client: raw `requests.post()` to `https://api.telegram.org/bot{BOT_TOKEN}/sendMessage`
  - Auth: `BOT_TOKEN` + `CHAT_ID` env vars
  - Usage: streams aggregated stdout/stderr logs from all supervised child processes to a Telegram chat every 2 seconds (`telegram_loop()`, `supervisor.py:75-86`); also sends a "Supervisor started" notification on boot. Fails silently (bare `except: pass`) if credentials are missing or the request errors.

**Google Drive / Sheets (photo-booth admin tooling, standalone scripts):**
- Google Drive API v3 - `camera_service/upload_files.py`, `camera_service/drive.py`
  - Client: `googleapiclient.discovery.build('drive', 'v3', credentials=...)`
  - Auth: service-account JSON key file, hardcoded filename `cedar-scene-477016-a0-51fe754b2e03.json` in `camera_service/upload_files.py:13` (file not present in repo - must be supplied out-of-band; **do not commit this file if found**)
  - Scope: `https://www.googleapis.com/auth/drive`
  - Usage: uploads signed photo-booth images (`{n}_signed.png`) to per-guest Drive folders, with folder links looked up from `camera_service/Satpic.xlsx`
- Google Sheets API v4 + OAuth (installed-app flow) - `camera_service/drive.py`
  - Client: `googleapiclient.discovery.build('sheets', 'v4', ...)`
  - Auth: OAuth 2.0 client-secret JSON (`client_secret_666956225711-....apps.googleusercontent.com.json`, hardcoded filename, not present in repo) + cached `token.pickle`
  - Scopes: `drive`, `spreadsheets`
  - Usage: bulk-creates 2000 Google Drive folders (one per expected photo-booth guest), sets each folder's permission to "anyone with link can view", and appends `{folder_number, folder_link}` rows to a hardcoded spreadsheet ID (`1dT3KXtuPwyFEuZVWcEuaRP5nZmFSFF4eYzhGtEE73vc`) via `camera_service/drive.py:56-64`
  - **Note:** this is a one-off provisioning script (`total_folders = 2000`), not part of the live runtime path

## Data Storage

**Databases:**
- None. No SQL/NoSQL database of any kind is used anywhere in the codebase.

**File Storage:**
- Local filesystem only, for:
  - Conversation history: `conversation_history.json` (repo root) - written/read by `liveapi.py` (`load_history()`/`save_history()`), keyed by recognized person identity, capped at `MAX_HISTORY_TURNS = 20` turns per person and `MAX_UNKNOWN_HISTORY = 6` turns for unrecognized guests
  - RAG corpus: `RAG/embeddings.npy` + `RAG/chunks.npy`, generated offline by `embedding_script.py` from markdown files in `documents/` (e.g. `documents/about_kaira.md`, `documents/director.md`, faculty bios)
  - Face recognition gallery: `face_reco/images/<person_name>/*.jpg` - one folder per known person, encoded into descriptors at process startup by `face_reco/facereco.py:preload_known_faces()`
  - Photo-booth Excel workbook: `camera_service/Satpic.xlsx` maps photo number → Google Drive folder link
  - Camera device selection persisted in `camera_index.txt` (single integer)

**Caching:**
- None (no Redis/Memcached). In-memory dicts/queues only, scoped to individual process lifetimes.

## Authentication & Identity

**User/Person Identity (not conventional auth):**
- Custom face-recognition-based "identity" system, not a login/auth provider:
  - `face_reco/cv.py` (+ `face_reco/facereco.py`) - subscribes to camera frames over ZMQ, runs dlib face detection/encoding, matches against pre-loaded descriptors from `face_reco/images/`, and publishes the confirmed identity (with debounce logic requiring 3 consecutive matching frames / 5 consecutive misses) to ZMQ topic `current_identity`
  - `liveapi.py` subscribes to this identity stream and uses it to select per-person conversation history and personalize the Gemini system prompt
- No user accounts, sessions, passwords, JWTs, or API-key-gated endpoints exist for end users; all "auth" in the system is either (a) service-to-service (Gemini API key, Telegram bot token, Google service-account credentials) or (b) the face-recognition identity mechanism above.

## Monitoring & Observability

**Error Tracking:**
- None (no Sentry/Bugsnag/etc.)

**Logs:**
- Python `logging` module, per-module loggers (`logging.getLogger(__name__)`) configured via `logging.basicConfig(level=logging.INFO, ...)` independently in each entry-point script (`kaira_core.py`, `liveapi.py`, `stt_processor.py`) - no centralized log aggregation
- `supervisor.py` captures stdout/stderr of every child process it launches and (a) prints to its own console and (b) batches and forwards to Telegram (see above) - this is the closest thing to centralized observability in the system

## CI/CD & Deployment

**Hosting:**
- None detected - designed for on-premise/kiosk deployment (single machine running all processes on `localhost`), not a hosted cloud service

**CI Pipeline:**
- None detected (no `.github/workflows/`, no `.gitlab-ci.yml`, no other CI config)

## Environment Configuration

**Required env vars:**
- `GENAI_API_KEY` - Gemini API key, required by `liveapi.py` (fatal if missing)
- `BOT_TOKEN`, `CHAT_ID` - Telegram bot credentials, optional, used by `supervisor.py`
- `KAIRA_DEMO_MODE` - optional flag read by `kaira_ui.py` to alter UI/demo behavior
- `VIRTUAL_ENV` - checked (not required) by `supervisor.py` to warn if no venv is active

**Secrets location:**
- `.env` file at repo root (git-ignored per `.gitignore`, not present in the working tree at analysis time)
- Google service-account / OAuth client-secret JSON files referenced by filename in `camera_service/upload_files.py` and `camera_service/drive.py` (both filenames embed what look like real Google Cloud project/client identifiers - treat as sensitive if these files are ever found locally; they are not committed to the repo)
- `token.pickle` (OAuth token cache for `camera_service/drive.py`) - not committed

## Webhooks & Callbacks

**Incoming:**
- `POST /offer` on `liveapi.py` (port 8082) - WebRTC SDP offer/answer signaling endpoint consumed by `webrtc_client.py` (KAIRA's audio playback client)
- `POST /offer` on `serve_camera.py` (port 9000) - WebRTC SDP offer/answer signaling endpoint consumed by `camera_recv.py` (camera frame relay)
- `POST /start_tracking`, `POST /stop_tracking`, `POST /track_frame`, `GET /tracking_status` on `tracking_service2_fixed.py` (FastAPI, port 8003) - person-tracking control/frame-submission API, intended to drive movement commands to a Jetson Nano over a raw TCP socket handshake (`tracking_config.py:send_yes_handshake()`, `192.168.10.2:6000`)

**Outgoing:**
- `liveapi.py` → Google Gemini Live API (WebSocket-based, via `google-genai` SDK)
- `webrtc_client.py` → `http://localhost:8082/offer` (KAIRA's own `liveapi.py`)
- `camera_recv.py` → `http://localhost:9000/offer` (KAIRA's own `serve_camera.py`)
- `supervisor.py` → `https://api.telegram.org/bot{BOT_TOKEN}/sendMessage`
- `camera_service/upload_files.py`, `camera_service/drive.py` → Google Drive/Sheets REST APIs

## Internal Message Bus (ZeroMQ) - Process Topology

Not a conventional "webhook," but the primary integration mechanism binding KAIRA's independent OS processes together. All addresses are `tcp://127.0.0.1:<port>` (localhost only):

| Port | Pattern | Publisher (bind) | Subscriber(s) (connect) | Topic | Payload |
|------|---------|-------------------|--------------------------|-------|---------|
| 5555 | PUB/SUB | `serve_camera.py` via `camera_recv.py` (`camera_recv.py` binds, relays WebRTC→ZMQ) | `face_reco/cv.py`, `camera_service/demo.py`, `camera_service/final2.py` | `camera_0` | raw video frame bytes + JSON meta (dtype/shape/send_time) |
| 5556 | PUB/SUB | `liveapi.py` | `kaira_core.py` | `ai_transcription` | JSON `{type: chunk|final, text}` - streaming Gemini response transcription |
| 5557 | PUSH/PULL | `kaira_core.py` (push) | `liveapi.py` (pull, binds) | n/a | JSON `{prompt, timestamp}` - user's transcribed speech, sent to trigger a Gemini session |
| 5558 | PUB/SUB | `face_reco/cv.py` | `liveapi.py` | `current_identity` | JSON `{identity, timestamp}` - debounced face-recognition result |

Full process/data flow: microphone (`kaira_core.py`) → local STT (`stt_processor.py`/RealtimeSTT) → ZMQ push (5557) → `liveapi.py` builds context (identity + history + RAG) → Gemini Live API → audio streamed back over WebRTC data channel (port 8082) to `webrtc_client.py`/`kaira_core.py` for playback, while transcription text streams back over ZMQ (5556) for on-screen display.

---

*Integration audit: 2026-08-12*
