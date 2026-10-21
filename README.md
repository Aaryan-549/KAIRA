# KAIRA

Voice assistant with an animated face, face recognition and a camera feed. Runs fully offline:
speech-to-text (RealtimeSTT/Whisper) → RAG over `RAG/*.npy` → Ollama LLM → Piper TTS.

## Run with Docker

```sh
xhost +local:            # let the container open windows on your display
docker compose up --build
```

Needs the NVIDIA container toolkit, a webcam at `/dev/video0`, and PulseAudio/PipeWire.
The first start downloads the LLM, Whisper, embedding and voice models into Docker volumes.
Use a different LLM with `KAIRA_LLM_MODEL=gemma3:4b docker compose up`.

## Run without Docker

```sh
uv sync
ollama pull qwen3.5:2b
python supervisor.py
```

Face models: download `dlib_face_recognition_resnet_model_v1.dat` and
`shape_predictor_68_face_landmarks.dat` from http://dlib.net/files/ into `face_reco/models/`.

## Processes (started by `supervisor.py`)

| Process | Role | ZMQ |
|---|---|---|
| `serve_camera.py` | Webcam → WebRTC (port 9000) | |
| `camera_recv.py` | WebRTC → frames | PUB :5555 |
| `face_reco/cv.py` | Face recognition (dlib) | SUB :5555, PUB :5558 |
| `brain.py` | RAG → Ollama → Piper | PULL :5557, SUB :5558, PUB :5556 |
| `main.py` | Mic + STT (`kaira_core.py`) and pygame UI (`kaira_ui.py`) | PUSH :5557, SUB :5556 |

Add people by putting photos in `face_reco/images/<Name>/`.
