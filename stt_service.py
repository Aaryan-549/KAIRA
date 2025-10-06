from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import speech_recognition as sr
from pydub import AudioSegment
import io
import uvicorn

app = FastAPI(title="KAIRA STT Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize speech recognizer
recognizer = sr.Recognizer()

@app.get("/")
def root():
    return {"message": "KAIRA STT Service running", "status": "active"}

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "stt"}

@app.post("/transcribe")
async def transcribe_audio(file: UploadFile = File(...)):
    """
    Transcribe uploaded audio file to text using Google Speech Recognition
    Supports various audio formats (wav, mp3, webm, etc.)
    """
    try:
        # Read audio file
        audio_bytes = await file.read()
        
        # Determine file format from content type or filename
        content_type = file.content_type or ""
        filename = file.filename or ""
        
        # Handle different audio formats
        if "webm" in content_type or filename.endswith(".webm"):
            format_type = "webm"
        elif "wav" in content_type or filename.endswith(".wav"):
            format_type = "wav"
        elif "mp3" in content_type or filename.endswith(".mp3"):
            format_type = "mp3"
        elif "ogg" in content_type or filename.endswith(".ogg"):
            format_type = "ogg"
        else:
            # Default to webm for browser recordings
            format_type = "webm"
        
        # Convert audio to WAV format for speech recognition
        audio_io = io.BytesIO(audio_bytes)
        
        try:
            audio_segment = AudioSegment.from_file(audio_io, format=format_type)
        except Exception as e:
            # Try as raw audio if format detection fails
            audio_segment = AudioSegment.from_file(audio_io)
        
        # Convert to WAV in memory
        wav_io = io.BytesIO()
        audio_segment.export(wav_io, format="wav")
        wav_io.seek(0)
        
        # Perform speech recognition
        with sr.AudioFile(wav_io) as source:
            # Adjust for ambient noise
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio_data = recognizer.record(source)
        
        # Recognize speech using Google Web Speech API
        try:
            text = recognizer.recognize_google(audio_data, language='en-US')
            return {
                "success": True,
                "text": text,
                "confidence": "high",
                "language": "en-US"
            }
        except sr.UnknownValueError:
            return {
                "success": False,
                "error": "Could not understand audio - speech was unclear",
                "text": "",
                "confidence": "none"
            }
        except sr.RequestError as e:
            return {
                "success": False,
                "error": f"Speech recognition service error: {str(e)}",
                "text": "",
                "confidence": "none"
            }
            
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Audio processing error: {str(e)}"
        )

@app.post("/transcribe_stream")
async def transcribe_stream(file: UploadFile = File(...)):
    """
    Transcribe audio with streaming support for real-time applications
    """
    try:
        audio_bytes = await file.read()
        
        # For streaming, we'll use a more aggressive noise reduction
        audio_io = io.BytesIO(audio_bytes)
        audio_segment = AudioSegment.from_file(audio_io, format="webm")
        
        # Normalize audio for better recognition
        normalized_audio = audio_segment.normalize()
        
        # Convert to WAV
        wav_io = io.BytesIO()
        normalized_audio.export(wav_io, format="wav", parameters=["-ac", "1", "-ar", "16000"])
        wav_io.seek(0)
        
        # Perform recognition with more aggressive settings
        with sr.AudioFile(wav_io) as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.3)
            audio_data = recognizer.record(source)
        
        text = recognizer.recognize_google(audio_data, language='en-US')
        
        return {
            "success": True,
            "text": text,
            "timestamp": audio_segment.duration_seconds,
            "processing": "stream"
        }
        
    except sr.UnknownValueError:
        return {
            "success": False,
            "error": "No speech detected in audio stream",
            "text": ""
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Stream processing error: {str(e)}"
        )

if __name__ == "__main__":
    print("Starting KAIRA STT Service...")
    uvicorn.run(
        "stt_service:app",
        host="0.0.0.0",
        port=8001,
        reload=True,
        log_level="info"
    )