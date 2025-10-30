from fastapi import FastAPI, Body, Response, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from gtts import gTTS
from pydub import AudioSegment
import tempfile
import os
import uvicorn
import io
import requests
import json
import base64
from deepgram import DeepgramClient
app = FastAPI(title="KAIRA TTS Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {"message": "KAIRA TTS Service", "status": "active"}

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "tts"}

@app.post("/synthesize_realtime")
async def synthesize_realtime(data: dict = Body(...)):
    """Fast TTS using Google TTS converted to WAV"""
    try:
        text = data.get("text", "").strip()
        if not text:
            raise HTTPException(status_code=400, detail="No text provided")
        
        # Use Google TTS
        tts = gTTS(text=text, lang='en', slow=False)
        
        # Save as MP3 first
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as mp3_file:
            mp3_filename = mp3_file.name
        
        # Save as WAV for pygame
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav_file:
            wav_filename = wav_file.name
        
        try:
            # Generate MP3
            tts.save(mp3_filename)
            
            # Convert MP3 to WAV using pydub
            audio = AudioSegment.from_mp3(mp3_filename)
            audio = audio.set_frame_rate(22050)  # Match pygame mixer settings
            audio = audio.set_channels(2)       # Stereo for pygame
            audio.export(wav_filename, format="wav")
            
            # Return WAV file
            with open(wav_filename, 'rb') as audio_file:
                audio_data = audio_file.read()
            
            return Response(
                content=audio_data,
                media_type="audio/wav",
                headers={"Content-Disposition": "inline; filename=speech.wav"}
            )
            
        finally:
            # Clean up temp files
            if os.path.exists(mp3_filename):
                os.unlink(mp3_filename)
            if os.path.exists(wav_filename):
                os.unlink(wav_filename)
                
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS error: {str(e)}")

@app.post("/synthesize_online_realtime_mp3")
async def synthesize_online_realtime_mp3(data: dict = Body(...)):
    """Deepgram TTS returning WAV audio"""
    try:
        text = data.get("text", "").strip()
        if not text:
            raise HTTPException(status_code=400, detail="No text provided")
        
        # Get API key from environment variable
        DEEPGRAM_API_KEY = "35b56dfa631b4ce1f1a420874c820355353d952a"
        if not DEEPGRAM_API_KEY:
            raise HTTPException(status_code=500, detail="DEEPGRAM_API_KEY not set")
        
        # Deepgram TTS API endpoint for WAV format
        url = "https://api.deepgram.com/v1/speak?model=aura-asteria-en&encoding=linear16&container=wav&sample_rate=24000"
        
        headers = {
            "Authorization": f"Token {DEEPGRAM_API_KEY}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "text": text
        }
        
        # Make request to Deepgram
        response = requests.post(url, headers=headers, json=payload)
        
        if response.status_code != 200:
            raise HTTPException(
                status_code=response.status_code,
                detail=f"Deepgram API error: {response.text}"
            )
        
        # Return the audio content as WAV
        return Response(
            content=response.content,
            media_type="audio/wav",
            headers={"Content-Disposition": "inline; filename=speech.wav"}
        )
        
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Request error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Deepgram TTS error: {str(e)}")

if __name__ == "__main__":
    print("Starting KAIRA TTS Service...")
    uvicorn.run("simple_tts_service:app", host="0.0.0.0", port=8004, reload=False)