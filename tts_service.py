from fastapi import FastAPI, Body, Response, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from gtts import gTTS
import pyttsx3
import io
import tempfile
import os
import uvicorn
from pydantic import BaseModel
from typing import Optional
import threading

app = FastAPI(title="KAIRA TTS Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize pyttsx3 engine for offline TTS
tts_engine = pyttsx3.init()
tts_engine.setProperty("rate", 150)  # Speech rate
tts_engine.setProperty("volume", 0.9)  # Volume level (0.0 to 1.0)

# Get available voices
voices = tts_engine.getProperty('voices')
if voices:
    # Try to set a female voice if available
    for voice in voices:
        if 'female' in voice.name.lower() or 'zira' in voice.name.lower():
            tts_engine.setProperty('voice', voice.id)
            break

class TTSRequest(BaseModel):
    text: str
    voice: Optional[str] = "default"
    speed: Optional[float] = 150
    volume: Optional[float] = 0.9
    language: Optional[str] = "en"

@app.get("/")
def root():
    return {"message": "KAIRA TTS Service running", "status": "active"}

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "tts"}

@app.get("/voices")
def get_available_voices():
    """Get list of available TTS voices"""
    try:
        voices = tts_engine.getProperty('voices')
        voice_list = []
        for voice in voices:
            voice_list.append({
                "id": voice.id,
                "name": voice.name,
                "languages": getattr(voice, 'languages', []),
                "gender": getattr(voice, 'gender', 'unknown')
            })
        return {"voices": voice_list}
    except Exception as e:
        return {"error": f"Could not retrieve voices: {str(e)}"}

@app.post("/synthesize")
async def synthesize_speech(request: TTSRequest):
    """
    Synthesize speech from text using Google TTS (online)
    Returns audio file as MP3
    """
    try:
        text = request.text.strip()
        if not text:
            raise HTTPException(status_code=400, detail="No text provided")
        
        # Use Google TTS for high quality synthesis
        tts = gTTS(text=text, lang=request.language, slow=False)
        
        # Save to memory buffer
        audio_buffer = io.BytesIO()
        tts.write_to_fp(audio_buffer)
        audio_buffer.seek(0)
        
        return StreamingResponse(
            io.BytesIO(audio_buffer.read()),
            media_type="audio/mpeg",
            headers={"Content-Disposition": "attachment; filename=speech.mp3"}
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"TTS synthesis error: {str(e)}"
        )

@app.post("/synthesize_offline")
async def synthesize_offline(request: TTSRequest):
    """
    Synthesize speech using offline pyttsx3 engine
    Returns WAV audio file
    """
    try:
        text = request.text.strip()
        if not text:
            raise HTTPException(status_code=400, detail="No text provided")
        
        # Configure engine properties
        tts_engine.setProperty('rate', int(request.speed))
        tts_engine.setProperty('volume', request.volume)
        
        # Create temporary file for audio output
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
            temp_filename = temp_file.name
        
        try:
            # Save speech to file
            tts_engine.save_to_file(text, temp_filename)
            tts_engine.runAndWait()
            
            # Read the generated audio file
            with open(temp_filename, 'rb') as audio_file:
                audio_data = audio_file.read()
            
            return Response(
                content=audio_data,
                media_type="audio/wav",
                headers={"Content-Disposition": "attachment; filename=speech.wav"}
            )
            
        finally:
            # Clean up temporary file
            if os.path.exists(temp_filename):
                os.unlink(temp_filename)
                
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Offline TTS error: {str(e)}"
        )

@app.post("/synthesize_realtime")
async def synthesize_realtime(data: dict = Body(...)):
    """
    Fast synthesis for real-time applications using offline TTS
    Optimized for speed over quality
    """
    try:
        text = data.get("text", "").strip()
        if not text:
            raise HTTPException(status_code=400, detail="No text provided")
        
        # Configure for faster speech
        tts_engine.setProperty('rate', 180)  # Slightly faster
        tts_engine.setProperty('volume', 0.9)
        
        # Create temporary file
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
            temp_filename = temp_file.name
        
        try:
            # Generate speech
            tts_engine.save_to_file(text, temp_filename)
            tts_engine.runAndWait()
            
            # Read and return audio
            with open(temp_filename, 'rb') as audio_file:
                audio_data = audio_file.read()
            
            return Response(
                content=audio_data,
                media_type="audio/wav",
                headers={
                    "Content-Disposition": "inline; filename=realtime.wav",
                    "Cache-Control": "no-cache"
                }
            )
            
        finally:
            if os.path.exists(temp_filename):
                os.unlink(temp_filename)
                
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Real-time TTS error: {str(e)}"
        )

@app.post("/speak_direct")
async def speak_direct(data: dict = Body(...)):
    """
    Speak text directly through system speakers (for local deployment)
    """
    try:
        text = data.get("text", "").strip()
        if not text:
            return {"error": "No text provided"}
        
        # Speak directly (non-blocking)
        def speak_async():
            tts_engine.say(text)
            tts_engine.runAndWait()
        
        # Run in separate thread to avoid blocking
        thread = threading.Thread(target=speak_async)
        thread.daemon = True
        thread.start()
        
        return {
            "success": True,
            "message": "Speech started",
            "text": text,
            "length": len(text)
        }
        
    except Exception as e:
        return {"error": f"Direct speech error: {str(e)}"}

if __name__ == "__main__":
    print("Starting KAIRA TTS Service...")
    uvicorn.run(
        "tts_service:app",
        host="0.0.0.0",
        port=8002,
        reload=True,
        log_level="info"
    )