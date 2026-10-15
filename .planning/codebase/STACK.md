# Technology Stack

**Analysis Date:** 2026-08-12

## Languages

**Primary:**
- Python 3.11+ (`pyproject.toml` declares `requires-python = ">=3.11"`) - Entire codebase (all services, UI, ML pipelines)

**Secondary:**
- None detected. No JS/TS, no shell build scripts beyond simple launchers.

## Runtime

**Environment:**
- CPython, Python >= 3.11 (project metadata), local dev interpreter observed at Python 3.14.6 (`python3 --version`)
- Locally installed system Python interpreter used via `uv run` (see `supervisor.py`), no containerization (no Dockerfile found)

**Package Manager:**
- `uv` (Astral) - primary manager, evidenced by `uv.lock` (717KB, present) and `supervisor.py` invoking `uv run <script>.py` for every service
- Lockfile: present (`uv.lock`)
- Legacy/duplicate dependency lists also exist: `requirements.txt` (repo root) and `camera_service/requirements.txt` - these appear to be pip-installable mirrors of the same dependency set, likely kept for environments without `uv`

## Frameworks

**Core:**
- FastAPI `>=0.121.2` - not used in the two headline entry-point services (`kaira_core.py`/`kaira_ui.py`), but powers `tracking_service2_fixed.py` (person-tracking REST API, port 8003) and is a declared dependency for camera-adjacent services
- aiohttp `>=3.13.2` + `aiohttp-cors` `>=0.8.1` - powers the WebRTC signaling servers: `liveapi.py` (port 8082) and `serve_camera.py` (port 9000)
- aiortc `>=1.14.0` + `av` `>=16.0.1` - WebRTC peer connections for both camera video streaming (`serve_camera.py`, `camera_recv.py`) and AI audio streaming (`liveapi.py`, `webrtc_client.py`)
- Pygame `>=2.6.1` - renders the animated face / main dashboard UI in `kaira_ui.py` and the photo-booth UI in `camera_service/demo.py` / `camera_service/final2.py`
- PyQt6-WebEngine `>=6.10.0` - declared dependency; no direct `PyQt6` import found in the currently active `.py` files at repo root (likely used for an embedded browser/webview feature not present in current entry points, or vestigial)

**AI / ML:**
- `google-genai` `>=1.50.1` (Gemini Live API client) - `liveapi.py` streams audio via `client.aio.live.connect(model="gemini-2.0-flash-live-001", ...)`
- `sentence-transformers` `>=5.1.2` - RAG embedding (`BAAI/bge-small-en-v1.5` in `embedding_script.py`, `liveapi.py`) and reranking (`BAAI/bge-reranker-base` `CrossEncoder` in `retrieval.py`)
- `dlib` `>=20.0.0` - face detection/recognition in `face_reco/facereco.py` (uses `dlib_face_recognition_resnet_model_v1.dat` and `shape_predictor_68_face_landmarks.dat` model files, expected under `face_reco/models/`, not committed)
- `RealtimeSTT` (`realtimestt>=0.3.104`) - streaming speech-to-text in `stt_processor.py` (wraps `faster-whisper`, model `small.en`)
- `openwakeword` `>=0.4.0` - declared dependency; no active import found in root-level `.py` files (wakeword `.tflite`/`.onnx` model files exist only in `.trash/`, indicating this feature was removed/disabled)
- `thefuzz` `>=0.22.1` - declared dependency for fuzzy string matching (misspelling-tolerant retrieval per commit history); not found imported in current root-level files (likely used inside `retrieval.py`'s conceptual predecessor or a currently-inactive path)
- `torch` `>=2.9.1` - backing dependency for `sentence-transformers`/`RealtimeSTT`/`faster-whisper`

**Testing:**
- None detected. No `pytest`, `unittest`, or test files found anywhere in the repository.

**Build/Dev:**
- No bundler/build tool required (pure Python scripts, no packaging/distribution config beyond `pyproject.toml` project metadata)
- No linter/formatter config found (no `.ruff.toml`, `.flake8`, `pyproject.toml` has no `[tool.ruff]`/`[tool.black]` sections)

## Key Dependencies

**Critical:**
- `pyzmq` `>=27.1.0` - ZeroMQ is the backbone of KAIRA's inter-process communication; every micro-process (STT/core, Gemini Live API, camera frame publisher, face recognition) talks over ZMQ PUB/SUB/PUSH/PULL sockets on `tcp://127.0.0.1:<port>` (see INTEGRATIONS.md for the full socket map)
- `pyaudio` `>=0.2.14` - microphone capture and speaker playback in `kaira_core.py`
- `opencv-python` `>=4.11.0.86` - frame capture/decoding across `serve_camera.py`, `camera_recv.py`, `face_reco/cv.py`, `tracking_service2_fixed.py`, `camera_service/demo.py`
- `numpy` `>=2.3.4` - frame buffers, audio buffers, embeddings across nearly every module
- `noisereduce` `>=3.0.3` - audio preprocessing (declared dependency, used in speech pipeline)
- `python-dotenv` `>=1.2.1` - loads `.env` for `liveapi.py` (Gemini API key) and `supervisor.py` (Telegram bot credentials)

**Infrastructure:**
- `requests` `>=2.32.5` - simple outbound HTTP (e.g. `supervisor.py` → Telegram Bot API)
- `uvicorn` `>=0.38.0` - ASGI server for the FastAPI tracking service (`tracking_service2_fixed.py`)
- `pandas` `>=2.3.3` / `openpyxl` `>=3.1.5` - reads/writes the photo-booth Excel mapping file `camera_service/Satpic.xlsx`
- `qrcode` `>=8.2` - generates QR codes for the photo-booth flow (`camera_service/demo.py`)
- `pillow` `>=12.0.0` - image compositing (photo frame overlay, signature pad) in `camera_service/demo.py`
- `google-api-python-client`, `google-auth-oauthlib`, `google-auth` (transitively required, not pinned in `pyproject.toml`/`requirements.txt` but imported directly) - Google Drive/Sheets upload scripts `camera_service/upload_files.py` and `camera_service/drive.py`. **Note:** these two files import `googleapiclient` and `google.oauth2`/`google_auth_oauthlib` packages that are absent from `pyproject.toml`, `requirements.txt`, and `camera_service/requirements.txt` - they will fail to run unless installed manually.

## Configuration

**Environment:**
- `.env` file (git-ignored, not present in working tree) loaded via `python-dotenv`:
  - `liveapi.py` requires `GENAI_API_KEY` (Gemini API key) - process exits fatally if missing
  - `supervisor.py` reads `BOT_TOKEN` and `CHAT_ID` (Telegram bot notifications) - optional, silently skipped if unset
- `kaira_ui.py` reads `KAIRA_DEMO_MODE` environment variable to toggle a demo/mock mode
- No `.env.example` or `.env.sample` committed - required variables are undocumented outside source code

**Build:**
- `pyproject.toml` (repo root) - project metadata + dependency list for `uv`
- `uv.lock` (repo root) - resolved/pinned dependency graph
- `requirements.txt` (repo root) and `camera_service/requirements.txt` - pip-compatible dependency lists (duplicated/legacy, may drift from `pyproject.toml`)
- `camera_index.txt` - single-line runtime config file storing the selected camera device index (read/written by the camera services, not a build artifact)
- `tracking_config.py` - Python-as-config module for Jetson Nano IP/port and tracking tuning constants (hardcoded `JETSON_IP = "192.168.10.2"`, `JETSON_PORT = 6000`)

## Platform Requirements

**Development:**
- Python >= 3.11
- `uv` package manager (referenced directly by `supervisor.py`'s process launcher)
- Webcam(s) + microphone/speakers for full functional testing
- Local network access to a Jetson Nano at `192.168.10.2:6000` for the tracking/movement handshake feature (`tracking_config.py`) - optional for core assistant functionality
- Dlib model files (`face_reco/models/dlib_face_recognition_resnet_model_v1.dat`, `.../shape_predictor_68_face_landmarks.dat`) must be manually placed - not present in repo (large binary assets)

**Production:**
- No deployment target detected (no Dockerfile, no CI/CD config, no cloud manifests found)
- Designed to run as a set of long-lived local OS processes orchestrated by `supervisor.py`, communicating over `localhost` ZMQ/HTTP/WebRTC - implies single-machine (kiosk-style) deployment, consistent with the "photo booth" / "reception robot" use case implied by asset names (`camera_service/sat robo-semi final.png`, Thapar University branding in `liveapi.py`'s system prompt)
- Windows-specific code paths exist (`launch_kaira.py` uses `venv\Scripts\python.exe`, `start cmd /K`), alongside Unix-specific paths (`gnome-terminal`/`konsole`/`xterm`, AppleScript for macOS) - cross-platform launcher, but primary dev machine referenced in `camera_service/upload_files.py` is Windows (`C:\Users\SHAURYA\...`)

---

*Stack analysis: 2026-08-12*
