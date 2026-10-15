# KAIRA

Voice assistant with an animated face, face recognition and a photo booth. Speech recognition,
answers and speech synthesis all run on Google Gemini; face recognition runs locally with OpenCV.

## Run

```sh
echo 'GEMINI_API_KEY=your-key' > .env
uv sync
uv run main.py
```

SPACE or the "Talk to Kaira" button starts a conversation; it keeps listening after each answer
until nobody speaks for 10 seconds or you say "stop Kaira". Scroll down for the camera page
(photo booth, team, Saturnalia site). ESC quits.

## Files

| File | Role |
|---|---|
| `main.py` | Starts `camera.py`, the voice core and the UI |
| `camera.py` | Webcam → frames on ZMQ :5555, recognised identity on :5558 |
| `kaira_core.py` | Mic → Gemini (transcribes + answers) → Gemini TTS → speaker |
| `kaira_ui.py` | pygame face, captions, camera page |
| `camera_service/demo.py` | Photo booth |
| `knowledge/*.md` | Everything KAIRA knows; sent with every question |
| `face_reco/images/<Name>/` | Photos of people to recognise |

Optional `.env` settings: `KAIRA_CHAT_MODEL`, `KAIRA_TTS_MODEL`, `KAIRA_VOICE`, `KAIRA_CAMERA` (webcam index).

## Windows

```powershell
powershell -ExecutionPolicy Bypass -File setup_windows.ps1   # once
start.bat
```
