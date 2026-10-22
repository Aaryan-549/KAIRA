# KAIRA

Voice assistant with an animated face, face recognition and a photo booth. Speech runs locally:
Whisper (speech-to-text) and Piper (text-to-speech). Only text goes to Google: a free Gemini text
model writes the answers. Recognised people are greeted by name; it knows when several people are there.

## Run

```sh
echo 'GEMINI_API_KEY=your-key' > .env
uv sync
uv run main.py
```

SPACE or the "Talk to Kaira" button starts a conversation (walking up as a known person does too);
it keeps listening until nobody speaks for 10 seconds or you say "stop Kaira". Talk over KAIRA to
interrupt it. With laptop speakers, KAIRA ignores mic sound quieter than `KAIRA_BARGE_IN_LEVEL`
(default 4000) while it talks, so it doesn't interrupt itself; lower it if you use headphones. Scroll down for the camera page
(photo booth, team, Saturnalia site). ESC quits.

## Files

| File | Role |
|---|---|
| `main.py` | Starts `camera.py`, the voice core and the UI |
| `camera.py` | Webcam → frames on ZMQ :5555, recognised identity on :5558 |
| `kaira_core.py` | Mic → Whisper (local) → Gemini text → Piper (local) → speaker, with barge-in |
| `kaira_ui.py` | pygame face, captions, camera page |
| `camera_service/demo.py` | Photo booth |
| `knowledge/*.md` | Everything KAIRA knows; sent with every question |
| `face_reco/images/<Name>/` | Photos of people to recognise |

Optional `.env` settings: `KAIRA_CHAT_MODEL`, `KAIRA_WHISPER_MODEL` (default `base.en`; `small.en` is more accurate but about 1.5s slower per question), `KAIRA_WHISPER_DEVICE` (`cpu`/`cuda`), `KAIRA_PIPER_VOICE`, `KAIRA_BARGE_IN_LEVEL`, `KAIRA_CAMERA` (webcam index).

## Windows

```powershell
powershell -ExecutionPolicy Bypass -File setup_windows.ps1   # once
start.bat
```
