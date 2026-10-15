# Testing Patterns

**Analysis Date:** 2026-08-12

## Test Framework

**Runner:**
- None detected. There is no `pytest`, `unittest`, or `nose` dependency in `/home/shaurya/Projects/KAIRA/pyproject.toml` or `/home/shaurya/Projects/KAIRA/requirements.txt`, no `pytest.ini`/`tox.ini`/`setup.cfg`, and no `[tool.pytest.ini_options]` section in `pyproject.toml`.
- No file in the active codebase matches `test_*.py`, `*_test.py`, or lives in a `tests/` directory. A search for `test`-named files across the repo (excluding `.trash/`) returned zero results.
- The **only** test-like artifact in the entire repository is `.trash/test_greeting_system.py`, which sits in the `.trash/` dead-code directory (see `/home/shaurya/Projects/KAIRA/.trash/`) alongside other retired modules (`greeting_manager.py`, `identity_processing.py`, `llm_service.py`, etc.). It is not wired into any runner and should not be treated as an example of current testing practice — it was written against code that has since been moved to `.trash/`.

**Assertion Library:**
- Not applicable — no test suite exists to assert against.

**Run Commands:**
```bash
# No test command exists in this repository.
# `uv run <script>.py` is used to run individual services/scripts directly
# (see supervisor.py's sequential_services / parallel_services definitions),
# but there is no equivalent `uv run pytest` or `make test` target.
```

## Test File Organization

**Location:**
- N/A — no active test files exist.

**Naming:**
- N/A.

**Structure:**
```
No tests/ directory, no test_*.py files, no *_test.py files in the active codebase.
```

## Test Structure

**Suite Organization:**
```python
# Not applicable. No test suites exist in the codebase.
```

**Patterns:**
- None to document. If a test suite is introduced, `pytest` would be the natural choice given the project already uses `uv` for dependency/execution management (see `uv.lock` at the repo root and `uv run` invocations throughout `supervisor.py`).

## Mocking

**Framework:** Not applicable — no mocking library (`unittest.mock`, `pytest-mock`, etc.) appears anywhere in the codebase.

**Patterns:**
```python
# Not applicable.
```

**What to Mock (if tests are added):**
- Hardware/IO-bound integrations would need mocking before unit tests are feasible: `pyaudio.PyAudio()` audio I/O in `kaira_core.py`, `zmq.Context()` sockets used throughout `kaira_core.py` and `liveapi.py` for inter-process messaging, the `google.genai` Live API client in `liveapi.py`, `aiortc.RTCPeerConnection` WebRTC signaling in `webrtc_client.py` and `liveapi.py`, and `dlib`/`cv2` face-recognition model calls in `face_reco/facereco.py` and `face_reco/cv.py`.
- The Jetson Nano TCP handshake in `tracking_config.py` (`send_yes_handshake`) and the Google Drive/Sheets API calls in `camera_service/drive.py` and `camera_service/upload_files.py` are also good mock candidates since they depend on external network services and credentials files.

**What NOT to Mock (if tests are added):**
- Pure functions with no I/O are the best starting point for unit tests without any mocking: `chunk_text` in `embedding_script.py`, `get_top_k_chunks` in `retrieval.py` (aside from the module-level `CrossEncoder` load), `load_people_images` in `face_reco/facereco.py`.

## Fixtures and Factories

**Test Data:**
```python
# Not applicable — no fixtures or factories exist.
```

**Location:**
- N/A. Static data used at runtime (not test fixtures) lives in `RAG/embeddings.npy`, `RAG/chunks.npy`, `documents/*.md`, and `conversation_history.json` at the repo root, but none of these are test fixtures — they are production runtime data.

## Coverage

**Requirements:** None enforced. No coverage tool (`coverage.py`, `pytest-cov`) is configured.

**View Coverage:**
```bash
# Not applicable — no coverage tooling is set up.
```

## Test Types

**Unit Tests:** None exist.

**Integration Tests:** None exist. Multi-service integration (audio pipeline, WebRTC signaling, ZMQ pub/sub between `kaira_core.py` and `liveapi.py`, face recognition, tracking service) is currently verified only by manually running `supervisor.py`, which launches all services as subprocesses and streams their logs (optionally to Telegram via `send_telegram` if `BOT_TOKEN`/`CHAT_ID` env vars are set).

**E2E Tests:** Not used. The closest equivalent is `tracking_config.py`'s `if __name__ == "__main__":` block, which performs a manual, human-observed handshake test against the Jetson Nano hardware when the file is run directly (`python tracking_config.py`) — this is a manual smoke test, not an automated E2E test.

## Common Patterns

**Async Testing:**
```python
# Not applicable — no async test infrastructure exists.
# Note for future test authors: liveapi.py and webrtc_client.py both mix
# asyncio event loops with background threads (e.g. WebRTCClient runs its
# own event loop in a dedicated thread via _start_event_loop in
# webrtc_client.py), which will require pytest-asyncio or equivalent
# thread/loop-aware fixtures if async tests are introduced.
```

**Error Testing:**
```python
# Not applicable — no automated tests exist to verify error-path behavior
# (e.g. the socket.timeout / ConnectionRefusedError / OSError branches in
# tracking_config.py's send_yes_handshake, or the RAG-load-failure fallback
# in liveapi.py) beyond manual, print-driven verification at runtime.
```

## Recommendation for New Test Coverage

Given zero existing test infrastructure, the highest-leverage starting points are:
1. Add `pytest` as a dev dependency in `pyproject.toml` and create a top-level `tests/` directory.
2. Start with pure-logic unit tests for `embedding_script.py`'s `chunk_text`, `retrieval.py`'s `get_top_k_chunks` (mocking the `CrossEncoder`), and `face_reco/facereco.py`'s `load_people_images`.
3. Add integration-style tests around the ZMQ message contracts between `kaira_core.py` and `liveapi.py` (the JSON payload shapes for `{"type": "chunk"|"final", "text": ...}` and `{"prompt": ..., "timestamp": ...}`), since these are the most brittle undocumented interfaces in the system.

---

*Testing analysis: 2026-08-12*
