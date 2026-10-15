# Codebase Concerns

**Analysis Date:** 2026-08-12

## CRITICAL: Leaked Google Cloud Service Account Key in Git History

**Live private key committed to a pushed remote branch:**
- The commit `1e031cfa5a6c81b5484fbafc88c28c5452fe4309` ("new branch", 2025-11-01) adds a file `service_key.json` containing a full Google Cloud **service account private key** (`"type": "service_account"`, `"project_id": "gladius-469818"`, `private_key_id`, and a complete `-----BEGIN PRIVATE KEY-----` PEM block).
- This commit is reachable from `remotes/origin/local_llm`, and `service_key.json` is present **at the tip** of that remote branch (`git ls-tree -r remotes/origin/local_llm` lists it), not just buried in history.
- It is not present on the current `yes` branch, but since it lives on a pushed remote branch, the secret is exposed to anyone with read access to the remote (e.g. GitHub), and simply deleting the file on `local_llm` will not remove it from history.
- Impact: full read/write access to whatever GCP resources this service account can reach (likely Drive/Sheets, given `camera_service/drive.py` and `camera_service/upload_files.py` use the same Google APIs).
- Fix approach:
  1. Rotate/revoke this service account key immediately in Google Cloud Console (IAM & Admin > Service Accounts) regardless of remaining repo work — treat the key as compromised.
  2. Purge `service_key.json` from all branches/history using `git filter-repo` (or BFG Repo-Cleaner), then force-push cleaned history to every affected remote branch (`local_llm` at minimum; audit others).
  3. Add `service_key.json`, `client_secret_*.json`, `token.pickle`, and `*.pem` to `.gitignore` (currently `.gitignore` has no entry for any of these — see "Secrets Not Gitignored" below).
  4. Confirm no other branches (`ojesh`, `kaira`, `main`, `total`, `final-plz`, `sign_integrate`, `dean-conclave`, etc.) carry credential files — `git ls-tree -r <branch>` was checked for the sampled branches above and came back clean, but a full audit across all ~15 remote branches is recommended.

## Secrets Not Gitignored

**`.gitignore` lacks entries for credential/token file patterns used by the codebase:**
- Files: `.gitignore` (project root)
- `camera_service/drive.py:10` hardcodes `CLIENT_SECRETS_FILE = 'client_secret_666956225711-....apps.googleusercontent.com.json'` and reads/writes `token.pickle` (OAuth refresh token) in the working directory — neither pattern (`client_secret_*.json`, `token.pickle`) is excluded.
- `camera_service/upload_files.py:13` hardcodes `CREDENTIALS_FILE = "cedar-scene-477016-a0-51fe754b2e03.json"` (a service-account key filename referencing GCP project `cedar-scene-477016`) in the same untracked-but-unprotected pattern.
- Impact: any developer who runs these scripts locally is one `git add -A` / accidental `git add .` away from committing live OAuth tokens or a service-account key (as already happened once — see above).
- Fix approach: add `token.pickle`, `client_secret_*.json`, `*-credentials.json`, `service_key.json`, `*.pem` to `.gitignore` immediately.

## Committed PII / User Conversation Data

**`conversation_history.json` is tracked in git and stores real transcripts keyed by recognized identity:**
- Files: `conversation_history.json` (tracked, see `git ls-files`), written by `liveapi.py:92-128` (`load_history`, `save_history`, `update_history`)
- The file persists actual user conversation turns (`role`/`parts` text) keyed by the person's name as resolved by face recognition (e.g. `"Ishan"`). Every time `main.py`/`liveapi.py` runs, this file is overwritten with new personal conversation data and — because it is tracked — can be committed and pushed, permanently exposing what identified individuals said to KAIRA.
- Impact: privacy/PII exposure for anyone whose face is in `face_reco/images/` and who talks to the assistant.
- Fix approach: add `conversation_history.json` to `.gitignore`, run `git rm --cached conversation_history.json`, and consider whether historical conversation data already pushed needs to be purged from history as well.

## Tech Debt

**No centralized configuration — ZMQ ports and Jetson IP duplicated across files:**
- Issue: ZMQ endpoint URLs (`tcp://127.0.0.1:5555` through `5558`) are hardcoded independently in `kaira_core.py:15-16`, `liveapi.py:40-42`, `face_reco/cv.py:15-16`, `camera_recv.py:8`, `camera_service/demo.py:46`, `camera_service/final2.py:51`, and `kaira_ui.py:847`. `JETSON_IP = "192.168.10.2"` is independently hardcoded in both `tracking_config.py:7` and `tracking_service2_fixed.py:26`.
- Impact: changing a port or IP requires editing 6+ files by hand; it is easy to update one and miss another, causing silent connection failures that are hard to diagnose (a service binds on the "old" port while another still tries the "new" one).
- Fix approach: introduce a single `config.py` (or `.env`-driven settings module) that all services import for ZMQ URLs, HTTP ports, and the Jetson IP/port.

**Duplicate/superseded photo-booth implementation left in place:**
- Issue: `camera_service/final2.py` (841 lines) and `camera_service/demo.py` (945 lines) are near-duplicate photo-booth UIs (same imports, same structure). `kaira_ui.py:865` only ever launches `demo.py` as a subprocess; nothing in the active codebase imports or launches `final2.py`.
- Files: `camera_service/final2.py`, `camera_service/demo.py`, launch site `kaira_ui.py:865`
- Impact: any bug fix or feature applied to `demo.py` is easy to forget to port to `final2.py` (or vice versa), and a future maintainer cannot tell from the filenames alone which is authoritative. `git log` shows `final2.py` was last touched 2025-11-10, `demo.py` 2025-11-16 (more recent), reinforcing that `demo.py` is the live file.
- Fix approach: delete `camera_service/final2.py` (or move it into `.trash/`) once confirmed unused, and rename `demo.py` to a descriptive production name (e.g. `photobooth_service.py`).

**Duplicate/inconsistent dependency manifests:**
- Issue: dependencies are declared in three places that can drift: `pyproject.toml` (uv-managed, source of truth per `uv.lock`), root `requirements.txt`, and `camera_service/requirements.txt`. `requirements.txt` includes `RealtimeSTT` (capitalized differently from `realtimestt` in `pyproject.toml`) and comments out `dlib` (`# dlib`) even though `face_reco/facereco.py` hard-requires `dlib` to import.
- Files: `pyproject.toml`, `requirements.txt`, `camera_service/requirements.txt`
- Impact: a developer using `pip install -r requirements.txt` instead of `uv sync` will get a different, inconsistent dependency set (missing `dlib`, `thefuzz`, `noisereduce`, `pyqt6-webengine`, etc. that are in `pyproject.toml` but not `requirements.txt`).
- Fix approach: pick one source of truth (the `pyproject.toml`/`uv.lock` pair, since `supervisor.py` and `launch_kaira.py` already assume `uv run`) and delete or auto-generate the `requirements.txt` files, or clearly document them as legacy/manual-install fallbacks.

**Stale/misleading run instructions:**
- Issue: `readthis.md` and `launch_kaira.py:26-28` both instruct running `face_recognition_service.py` as a top-level script, but that file no longer exists at the repo root — it was moved to `.trash/face_recognition_service.py` and replaced by `face_reco/cv.py` (which is what `supervisor.py:34-38` actually launches).
- Files: `readthis.md`, `launch_kaira.py:14-40`, contrast with `supervisor.py:20-39`
- Impact: following `readthis.md` or using `launch_kaira.py` (as opposed to `supervisor.py`) fails immediately with "script not found" for the face-recognition step; there appear to be two competing, out-of-sync launchers.
- Fix approach: delete `launch_kaira.py` (superseded by `supervisor.py`) or update it to match; update/replace `readthis.md`.

**README.md describes an architecture that no longer exists:**
- Issue: `README.md` documents services and files that are not present anywhere in the repository: `speaking_face.py`, `kaira_launcher.py`, `stt_service.py` (port 8001), `simple_tts_service.py` (port 8004), `llm_service.py` (port 8003). The only trace of `llm_service.py` is the dead copy in `.trash/llm_service.py`.
- Files: `README.md` (entire "System Architecture", "Core Components", "Configuration", and "Troubleshooting" sections, e.g. lines 54-207, 461-536, 622-660)
- Impact: README is actively misleading for onboarding — none of the "Getting Started" instructions match the real entry points (`main.py`, `supervisor.py`, `kaira_core.py`, `kaira_ui.py`, `liveapi.py`).
- Fix approach: rewrite README against the current architecture (see `.planning/codebase/ARCHITECTURE.md`/`STRUCTURE.md` if present), or clearly mark it as historical/outdated.

**`.trash/` directory is fully tracked in git, including binary model files:**
- Issue: `.trash/` (11 files, ~492KB, including `hey_kairaa.onnx` and `hey_kairaa.tflite` — wake-word models for a feature the commit history shows was explicitly removed: `fb29d7d "...removed wakeword..."`) is committed rather than gitignored.
- Files: `.trash/demo_ui.py`, `.trash/detect_webcam.py`, `.trash/face_recognition_service.py`, `.trash/generate_vip_greetings.py`, `.trash/greeting_manager.py`, `.trash/hey_kairaa.onnx`, `.trash/hey_kairaa.tflite`, `.trash/identity_processing.py`, `.trash/llm_service.py`, `.trash/temp_voice.py`, `.trash/test_greeting_system.py`
- Impact: dead code and binary blobs bloat the repository and confuse future contributors about which face-recognition/greeting/wake-word implementation is authoritative (e.g. `.trash/identity_processing.py` vs. the live `face_reco/facereco.py` — both implement dlib-based face identification independently).
- Fix approach: either delete `.trash/` entirely, or add it to `.gitignore` and `git rm -r --cached .trash/` so future scratch files aren't committed.

**Large binary assets committed directly to git (repo bloat):**
- Issue: `face_reco/images/` contains 60+ people's photos, many 500KB-1.8MB each (e.g. `face_reco/images/Javed Ali/Javed_Ali_4.webp` at 1.8MB, `face_reco/images/Kulbir Singh/Kulbir_Singh_3.jpg` at 1.4MB), plus `uv.lock` at 704KB and various PNGs in `camera_service/` and `team/`.
- Files: `face_reco/images/**`, `uv.lock`, `camera_service/*.png`, `team/*`
- Impact: slow clones, large repo size growth over time, and (separately from size) a privacy concern — see "Committed Named Individuals' Face Photos" below.
- Fix approach: move face images to external/private storage (not needed for code review, only for runtime), or use Git LFS if they must stay versioned.

## Known Bugs / Fragile Areas

**Camera opened fresh on every WebRTC offer with no singleton/reuse guard:**
- Files: `serve_camera.py:92-114` (`offer()` handler), `serve_camera.py:11-42` (`WebcamTrack.__init__`)
- Symptoms: `offer()` calls `WebcamTrack(camera_index=0)` — i.e. a brand-new `cv2.VideoCapture(0)` — on every single `/offer` POST, with no check for whether the camera is already open elsewhere. If a peer reconnects (e.g. after a network blip) before the previous `RTCPeerConnection` fully tears down, the second `cv2.VideoCapture(0)` can fail to open the already-locked device, or two capture handles can silently fight over frames.
- Trigger: any WebRTC renegotiation/reconnect from `camera_recv.py` or `camera_service/demo.py` while a prior connection's `WebcamTrack` hasn't released the device yet.
- Note: `CAMERA_UPDATE_SUMMARY.md` and the commit message `834bf43 "fixed camera duplication issue..."` both reference a "SHARED Camera (singleton)" pattern that is **not present** in the current `serve_camera.py` — the documentation describes behavior the code doesn't implement, suggesting either the fix was reverted or the docs describe an earlier, different implementation.
- Workaround: none currently; relies on clients not reconnecting quickly.

**Face recognition (`face_reco/facereco.py`) requires model files that do not exist anywhere in the repo:**
- Files: `face_reco/facereco.py:7-14`
- Symptoms: `FACE_ENCODER_PATH` and `SHAPE_PREDICTOR_PATH` point at `face_reco/models/dlib_face_recognition_resnet_model_v1.dat` and `face_reco/models/shape_predictor_68_face_landmarks.dat`. The `face_reco/models/` directory does not exist in the repo (confirmed via directory listing), and no `.dat` file exists anywhere in the tree.
- Trigger: importing `face_reco/facereco.py` (which happens at module import time inside `face_reco/cv.py:9`, i.e. every run of the face-identification service) raises a `RuntimeError` from dlib ("Unable to open ... file") — this is **not** caught by the `except ImportError` guard in `face_reco/cv.py:8-13`, because dlib raises `RuntimeError`/`SystemError`, not `ImportError`. The whole `cv.py` process would crash on startup rather than gracefully degrading to "display only" mode as the code comments imply.
- Impact: face recognition is broken out-of-the-box for anyone who clones the repo without separately obtaining these two dlib model files from an undocumented external source (README.md has no mention of downloading them).
- Fix approach: document the model download step (or vendor the files via Git LFS / a setup script), and change the guard in `face_reco/cv.py` to also catch `RuntimeError`/general `Exception` around the `facereco` import so the fallback message is actually reachable.

**Bare/broad `except` blocks swallow errors silently:**
- Files: `kaira_ui.py:536`, `kaira_ui.py:924`, `kaira_ui.py:1273`, `supervisor.py:67`, `supervisor.py:131` (bare `except:`); 76 total `except Exception`/bare-except blocks across the Python codebase.
- Impact: failures (e.g. a missing icon image, a failed Telegram POST, a socket close error) are silently discarded with no log line in several cases, making production issues hard to diagnose from logs alone.
- Fix approach: replace bare `except:` with `except Exception:` at minimum, and add a `logger.debug/warning` call in each — especially `supervisor.py:67` (`send_telegram`), which currently fails silently if the Telegram API call errors, hiding operational alerting failures.

**`cv2.imshow` debug window left in the production identity-recognition service:**
- Files: `face_reco/cv.py:131-134`
- Impact: `main()` calls `cv2.imshow("CV Script - Camera 1 (Live)", frame)` and `cv2.waitKey(1)` unconditionally in the frame-processing loop. On a headless/kiosk deployment (no X display, or a robot without a debug monitor attached) this will throw at runtime; even where a display is available, it forces a GUI window to exist purely for debugging inside what `supervisor.py` treats as a background service.
- Fix approach: gate the `imshow`/`waitKey` calls behind a `DEBUG_MODE` flag (there's already a `DEBUG_MODE` constant defined but unused for this purpose in `tracking_config.py:37`).

**Unauthenticated plaintext command channel to the Jetson Nano tracking robot:**
- Files: `tracking_config.py:46-112` (`send_yes_handshake`), `tracking_service2_fixed.py:26-29`
- Issue: the handshake/command protocol to the Jetson Nano (`YES`, `FORWARD`, `BACKWARD`, `TURN_LEFT`, `TURN_RIGHT`, `STOP` in `tracking_config.py:16-23`) is a raw TCP socket with no authentication, encryption, or message signing — any device on the same Ethernet segment (`192.168.10.0/24`) can send `FORWARD`/`TURN_LEFT` etc. to the robot's motor controller.
- Impact: low in an isolated point-to-point Ethernet link (KAIRA laptop <-> Jetson Nano), but if this network is ever bridged to a shared/public network, it is a physical-safety-relevant motor-control channel with no access control.
- Fix approach: at minimum add a shared-secret token in the handshake payload; ideally move to a signed/authenticated protocol before any network bridging.

## Security Considerations

**Google Drive folders created with public "anyone can read" permission:**
- Files: `camera_service/drive.py:45-54` (`set_folder_permission`)
- Risk: every folder created by `camera_service/drive.py:main()` is granted `{'type': 'anyone', 'role': 'reader'}` — i.e. anyone with the link (no Google account required) can view the photobooth photos inside. Combined with `camera_service/drive.py:15` writing sequentially numbered folder links (`Folder_1`, `Folder_2`, ...) into a Google Sheet, this is broad but not brute-forceable without the sheet.
- Files: `camera_service/drive.py`
- Current mitigation: none — this is the intended sharing mechanism (so attendees can access their own photo folder via QR code), but it means anyone who obtains a link (e.g. via the spreadsheet, `SPREADSHEET_ID = '1dT3KXtuPwyFEuZVWcEuaRP5nZmFSFF4eYzhGtEE73vc'` hardcoded at `camera_service/drive.py:15`) can browse every attendee's photos.
- Recommendation: confirm this is an accepted product trade-off for the event use case; if not, switch to per-folder unique unguessable sharing or restrict to "anyone with the link" scoped per-folder rather than exposing the shared spreadsheet ID in source.

**Windows-specific absolute path hardcoded in an upload script:**
- Files: `camera_service/upload_files.py:11` — `FOLDER_PATH = r"C:\Users\SHAURYA\OneDrive\Desktop\KAIRA\camera_service\signed_photos"`
- Risk: not a direct security issue, but reveals the original developer's local username/machine layout in source control, and makes the script non-portable (fails on Linux/macOS, and fails for any other Windows user without editing source).
- Recommendation: derive the path relative to the script (`Path(__file__).parent / "signed_photos"`) as is already done correctly in `embedding_script.py:60-61`.

## Privacy Considerations

**Committed named individuals' face photos used for biometric recognition:**
- Files: `face_reco/images/<Full Name>/*.{jpg,png,jpeg,webp}` (60+ real named faculty/staff/student directories, e.g. `face_reco/images/Rinkle Rani`, `face_reco/images/Rafat Siddique`)
- Risk: these are real people's photos, used as biometric face-recognition training data, committed to git with their full names as directory names. If this repository (or any of its ~15 remote branches) is or becomes public, this constitutes a real biometric-data exposure for identifiable individuals who likely did not consent to their photos being stored in a public code repository.
- Recommendation: verify the repo's visibility (private vs. public) and access control; if there's any chance of public exposure, move this dataset out of git into access-controlled storage and load at runtime instead.

## Test Coverage Gaps

**No automated test suite exists:**
- What's not tested: nothing in the active codebase has automated tests. The only test-like file, `.trash/test_greeting_system.py`, is in the trash directory (dead code) and covers a feature (VIP greetings) that is not wired into the live system.
- Files: repository-wide — no `pytest`/`unittest` configuration, no `tests/` directory, no CI config found.
- Risk: the highest-complexity/most fragile logic (`kaira_core.py` state machine with threading + timers, `tracking_service2_fixed.py`, `serve_camera.py` camera lifecycle, `face_reco/facereco.py` recognition thresholding) has zero regression protection; every fix or refactor risks silently reintroducing race conditions or breaking service startup ordering.
- Priority: High for `kaira_core.py`'s conversation-mode/recording state machine and `serve_camera.py`'s camera lifecycle, given both are documented above as already-fragile.

---

*Concerns audit: 2026-08-12*
