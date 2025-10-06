from fastapi import FastAPI, Body, Response
from fastapi.middleware.cors import CORSMiddleware
from gtts import gTTS
import io

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {"message": "TTS Service running"}

@app.post("/synthesize")
async def synthesize(data: dict = Body(...)):
    text = data.get("text", "")
    if not text.strip():
        return Response(status_code=400, content="No text provided")
    try:
        tts = gTTS(text=text, lang='en')
        audio_fp = io.BytesIO()
        tts.write_to_fp(audio_fp)
        audio_fp.seek(0)
        return Response(content=audio_fp.read(), media_type="audio/mpeg")
    except Exception as e:
        return Response(status_code=500, content=f"TTS error: {e}")