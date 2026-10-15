# Coding Conventions

**Analysis Date:** 2026-08-12

## Naming Patterns

**Files:**
- Snake_case for modules: `stt_processor.py`, `webrtc_client.py`, `tracking_config.py`, `camera_recv.py`.
- Service/entry-point scripts are named after their role: `serve_camera.py`, `launch_kaira.py`, `supervisor.py`, `liveapi.py`.
- No package-style layout at the repo root — most modules live directly in `/home/shaurya/Projects/KAIRA/` and import each other via flat relative imports (e.g. `from stt_processor import STTProcessor` in `kaira_core.py`).
- Sub-areas get their own directory without `__init__.py` in most cases: `face_reco/`, `RAG/`, `documents/`, `team/`. Only `camera_service/` has an `__init__.py` (`camera_service/__init__.py`).
- Some filenames signal ad-hoc iteration rather than a stable module name, e.g. `tracking_service2_fixed.py` and `camera_service/final2.py` — treat these as the canonical/active versions, not the plainer-named siblings if any exist.

**Classes:**
- PascalCase throughout: `KAIRACore` (`kaira_core.py`), `KAIRAUI` (`kaira_ui.py`), `STTProcessor` (`stt_processor.py`), `WebRTCClient` (`webrtc_client.py`), `WebcamTrack` (`serve_camera.py`).

**Functions & Methods:**
- snake_case throughout, e.g. `start_audio_input_stream`, `_on_stt_full_sentence`, `draw_dashboard_page`.
- Private/internal helpers are prefixed with a single leading underscore by convention, not enforced by tooling: `_enter_conversation_mode`, `_cancel_inactivity_timer`, `_process_stt_results` in `kaira_core.py`; `_bring_demo_to_front` in `kaira_ui.py`.
- Thread worker methods are consistently suffixed `_worker`: `_transcription_subscriber_worker`, `_audio_playback_worker` (`kaira_core.py`), `identity_subscriber_worker`, `prompt_receiver_worker` (`liveapi.py`).

**Variables:**
- snake_case for locals and instance attributes (`self.state_lock`, `self.recording_timeout`).
- Module-level globals in service scripts use a `g_` prefix to signal shared mutable state guarded by a lock, e.g. `g_current_person_state`, `g_conversation_history`, `g_unknown_history` in `liveapi.py` (see `g_current_person_lock`, `g_conversation_history_lock` immediately adjacent to each).
- Constants are SCREAMING_SNAKE_CASE at module scope: `AI_PROMPT_PUSH_URL`, `AI_TRANSCRIPTION_SUB_URL` (`kaira_core.py`); `JETSON_IP`, `TRACKING_SERVICE_PORT`, `COMMANDS` (`tracking_config.py`); `HISTORY_FILE`, `MAX_HISTORY_TURNS` (`liveapi.py`).

**Types:**
- No dataclasses or Pydantic models observed. State is represented with plain `dict`s (`self.state = {...}` in `kaira_core.py`) and `Dict[str, ...]` / `List[Dict[str, any]]` type hints in `liveapi.py`.

## Code Style

**Formatting:**
- No formatter config found (no `.prettierrc`, `pyproject.toml` `[tool.black]`/`[tool.ruff]` section, `.flake8`, or `.pylintrc`). `pyproject.toml` only declares `[project]` metadata and dependencies — see `/home/shaurya/Projects/KAIRA/pyproject.toml`.
- Style is not enforced by any tool; consistency is manual. When adding code, match the surrounding file's indentation (4 spaces) and quote style rather than introducing a new formatter.
- Mixed single/double quote usage within the same file is common (e.g. `kaira_core.py` uses both `'...'` for dict keys/URLs and `f"..."` for log/print messages) — follow the nearest existing usage in the file being edited rather than picking one style globally.

**Linting:**
- No linter configured (`ruff`, `flake8`, `pylint` all absent). No `pytest.ini`/`tox.ini`/`setup.cfg` either.
- `# type: ignore` comments appear at specific lines where third-party stubs are missing or dynamic typing is used, e.g. `liveapi.py:21` (`from retrieval import get_top_k_chunks  # type: ignore`), `face_reco/facereco.py:12-14` (`dlib` calls), `liveapi.py:268-273` (`google-genai` types). Follow this pattern (inline `# type: ignore` at the specific offending line) rather than suppressing whole files.

## Import Organization

**Order:**
Imports are not strictly grouped (no isort/ruff import sorting enforced), but the dominant pattern across files is:
1. Standard library (`os`, `sys`, `threading`, `time`, `logging`, `json`, `queue`)
2. Third-party packages (`numpy`, `pyaudio`, `zmq`, `aiohttp`, `cv2`, `dlib`, `google.genai`)
3. Local/project modules (`from stt_processor import STTProcessor`, `from webrtc_client import WebRTCClient`, `from retrieval import get_top_k_chunks`)

See `kaira_core.py:1-10` and `liveapi.py:1-24` for representative examples, including `liveapi.py`'s defensive `try/except ImportError` fallback around the local `retrieval` import.

**Path Aliases:**
- None. All imports are flat module names resolved relative to the repo root (scripts are run with `uv run <script>.py` from the project root per `supervisor.py`'s `sequential_services`/`parallel_services` definitions).

## Error Handling

**Patterns:**
- Broad `except Exception as e:` blocks are the dominant pattern, almost always paired with a `logger.error(f"...: {e}")` or `print(f"❌ ...: {e}")` call rather than re-raising. See `kaira_core.py` (`start_audio_input_stream`, `audio_input_callback`, `_process_stt_results`), `liveapi.py` (`load_history`, `save_history`, `run_gemini_session`).
- Bare `except:` (no exception type) appears in a handful of places and should be avoided in new code: `supervisor.py:67` (`send_telegram`), `supervisor.py:131` (`cleanup`), `kaira_ui.py:536,924,1273`.
- Specific exception types are used when the failure mode is well understood, e.g. `tracking_config.py`'s `send_yes_handshake` distinguishes `socket.timeout`, `ConnectionRefusedError`, and `OSError` with tailored messages before falling back to a generic `Exception` handler.
- Timeout-guarded lock acquisition is used for cross-thread state safety: `kaira_core.py`'s `_process_stt_results` calls `self.state_lock.acquire(timeout=5.0)` and logs a `CRITICAL` message if the lock cannot be acquired, rather than blocking indefinitely.
- Startup-critical failures call `exit(1)` / `sys.exit(1)` directly after printing/logging a fatal message: `liveapi.py:32` (missing `GENAI_API_KEY`), `camera_service/upload_files.py` (missing Excel file), `supervisor.py:151` (required service failed to start).
- Non-critical subsystem failures (e.g. RAG data load) degrade gracefully instead of crashing: `liveapi.py:49-57` wraps RAG model/embedding loading in try/except and sets `embedding_model = None` on failure, then checks for `None` later in `load_context_files` before using it.

## Logging

**Framework:** Python standard-library `logging`, configured per-module via `logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')` — see `kaira_core.py:12`, `stt_processor.py:6-10`, `liveapi.py:26`.

**Patterns:**
- Each module gets its own logger via `logger = logging.getLogger(__name__)` (or a named logger like `logging.getLogger("KAIRA_Live_Server")` in `liveapi.py:27`).
- Third-party library loggers are explicitly quieted: `logging.getLogger('faster_whisper').setLevel(logging.WARNING)`, `logging.getLogger('RealtimeSTT').setLevel(logging.WARNING)` in `stt_processor.py:11-12`.
- `logger.info(...)` is used liberally for lifecycle/state-transition tracing (thread start/stop, connection state changes, mode transitions); `logger.error(...)` for caught exceptions; `logger.warning(...)` for recoverable/blocked actions (e.g. `"Recording blocked: KAIRA is still speaking"` in `kaira_core.py`).
- Outside of `logging`, top-level orchestration scripts (`main.py`, `tracking_config.py`, `supervisor.py`, `embedding_script.py`, `face_reco/facereco.py`) use plain `print()` for user-facing status output, frequently decorated with emoji prefixes (✅, ❌, 📡, 🎯, ⚡, 🤝) to visually distinguish success/failure/info at a glance. When adding output to these scripts, match the emoji-prefixed `print()` convention; when adding output inside a class/service module that already uses `logging`, use `logger.info/warning/error` instead of `print`.

## Comments

**When to Comment:**
- Section-divider comments (`# --- Section Name ---` or `# ========== SECTION ==========`) are used in config/script files to group related constants or steps, e.g. `tracking_config.py` (`# --- Jetson Nano Ethernet Configuration ---`), `camera_service/upload_files.py` (`# ========== CONFIG ==========`).
- Inline comments explain non-obvious magic numbers or protocol details, e.g. `tracking_config.py:32` (`# Give up after 1 second at 30fps`), `kaira_core.py:225` (`silence = b'\x00\x00' * 16000` with a preceding log statement explaining intent).
- Numbered step comments appear in top-level orchestration functions, e.g. `main.py:13-23` (`# 1. Initialize Core`, `# 2. Initialize UI...`).

**Docstrings:**
- Present but inconsistent. Module-level docstrings appear at the top of some config/utility files (`tracking_config.py:1-4`). Function docstrings are used selectively for non-obvious utility functions (`embedding_script.py`'s `read_markdown_files`, `chunk_text`, `process_folder` all have one-line `"""..."""` docstrings). Core classes like `KAIRACore` (`kaira_core.py`) and `WebRTCClient` (`webrtc_client.py`) have no class or method docstrings — behavior is conveyed through method names and inline comments instead.
- Type hints are used inconsistently and only in newer/smaller modules: `retrieval.py`, `embedding_script.py`, and parts of `liveapi.py` (`Optional`, `List`, `Dict` from `typing`) use them; most of `kaira_core.py`, `kaira_ui.py`, `webrtc_client.py`, and `stt_processor.py` do not.

## Function Design

**Size:** No enforced limit. Functions range from a handful of lines (`get_current_person` in `liveapi.py`) to 60+ lines with nested try/except and threading logic (`_process_stt_results` in `kaira_core.py`, `run_gemini_session`/`stream_gemini_audio` in `liveapi.py`). Prefer keeping new functions under ~50 lines and extracting a helper when a function mixes multiple responsibilities (state mutation + I/O + logging), matching the existing decomposition style in `kaira_core.py` (e.g. `_enter_conversation_mode` vs. `_start_inactivity_timer` vs. `_cancel_inactivity_timer` as separate small methods).

**Parameters:** Config-heavy classes accept a callback via constructor injection rather than global state, e.g. `STTProcessor(on_full_sentence_text=...)` in `stt_processor.py`, `WebRTCClient(audio_queue, server_url=...)` in `webrtc_client.py`. Default parameter values are used for tunables (`chunk_size: int = 512, overlap: int = 50` in `embedding_script.py`).

**Return Values:** Functions that can fail return a tuple of `(success: bool, message: str, ...)` rather than raising, when the caller needs to branch on the outcome without exception handling — see `tracking_config.py`'s `send_yes_handshake` returning `(bool, str, socket|None)`. Simpler lookups return `None`/empty collections on the "not found" path instead of raising, e.g. `get_face_descriptor` in `face_reco/facereco.py` returns `None` if no descriptors were extracted.

## Module Design

**Exports:** No `__all__` declarations or explicit export lists anywhere in the codebase. Modules are imported by name (`from stt_processor import STTProcessor`) and everything at module scope is implicitly importable.

**Module-level side effects:** Several modules perform expensive work (model loading, socket binding) at import time rather than behind a function or `if __name__ == "__main__":` guard, which is important to know before importing them for reuse: `retrieval.py:4` (`reranker = CrossEncoder('BAAI/bge-reranker-base')` at module scope), `face_reco/facereco.py:12-14` and `:55` (`dlib` model loading and `known_faces = preload_known_faces()` at import time), `liveapi.py:44-53` (ZMQ context/socket binding and RAG model load at module scope). New modules intended to be imported by other modules should guard heavy initialization behind a function or class constructor instead of following this pattern.

**Barrel Files:** Not used. `camera_service/__init__.py` (`camera_service/__init__.py`) is present but is a near-empty marker file, not a re-export barrel.

## Dead Code

**`.trash/` directory** (`/home/shaurya/Projects/KAIRA/.trash/`) contains retired Python modules and model files that are no longer part of the active codebase: `demo_ui.py`, `detect_webcam.py`, `face_recognition_service.py`, `generate_vip_greetings.py`, `greeting_manager.py`, `identity_processing.py`, `llm_service.py`, `temp_voice.py`, `test_greeting_system.py`, plus wakeword model binaries `hey_kairaa.onnx` / `hey_kairaa.tflite`. Do not import from or extend files in `.trash/` — treat it as an archive of superseded implementations (note `test_greeting_system.py` is the only test-like file in the whole repository, and it lives in this dead-code directory rather than an active test suite).

---

*Convention analysis: 2026-08-12*
