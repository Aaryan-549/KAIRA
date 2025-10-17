"""
Enhanced TTS Service for KAIRA with improved audio quality
"""

from fastapi import FastAPI, Body, Response, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from gtts import gTTS
from pydub import AudioSegment
from pydub.effects import normalize, compress_dynamic_range
import tempfile
import os
import uvicorn
import io
import numpy as np

app = FastAPI(title="KAIRA TTS Service Enhanced", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {
        "message": "KAIRA TTS Service Enhanced", 
        "status": "active",
        "version": "2.0.0"
    }

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "tts_enhanced"}

@app.post("/synthesize_realtime")
async def synthesize_realtime(data: dict = Body(...)):
    """
    Enhanced TTS with optimized audio for mouth animation
    Returns WAV with consistent amplitude for better visualization
    """
    try:
        text = data.get("text", "").strip()
        if not text:
            raise HTTPException(status_code=400, detail="No text provided")
        
        # Generate speech with gTTS
        tts = gTTS(text=text, lang='en', slow=False)
        
        # Create temporary files
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as mp3_file:
            mp3_filename = mp3_file.name
        
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav_file:
            wav_filename = wav_file.name
        
        try:
            # Save MP3
            tts.save(mp3_filename)
            
            # Load and process audio
            audio = AudioSegment.from_mp3(mp3_filename)
            
            # Enhance audio quality
            # 1. Normalize volume
            audio = normalize(audio)
            
            # 2. Apply dynamic range compression for consistent amplitude
            audio = compress_dynamic_range(audio, threshold=-20.0, ratio=4.0)
            
            # 3. Set optimal parameters for web playback
            audio = audio.set_frame_rate(44100)  # CD quality
            audio = audio.set_channels(2)  # Stereo
            audio = audio.set_sample_width(2)  # 16-bit
            
            # 4. Boost overall volume slightly
            audio = audio + 3  # +3dB
            
            # Export as WAV
            audio.export(
                wav_filename,
                format="wav",
                parameters=["-ac", "2", "-ar", "44100"]
            )
            
            # Read and return audio
            with open(wav_filename, 'rb') as audio_file:
                audio_data = audio_file.read()
            
            return Response(
                content=audio_data,
                media_type="audio/wav",
                headers={
                    "Content-Disposition": "inline; filename=speech.wav",
                    "Cache-Control": "no-cache"
                }
            )
            
        finally:
            # Cleanup
            if os.path.exists(mp3_filename):
                os.unlink(mp3_filename)
            if os.path.exists(wav_filename):
                os.unlink(wav_filename)
                
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"TTS error: {str(e)}"
        )

@app.post("/synthesize_with_metadata")
async def synthesize_with_metadata(data: dict = Body(...)):
    """
    Generate speech with timing metadata for precise mouth sync
    Returns audio and timing information
    """
    try:
        text = data.get("text", "").strip()
        if not text:
            raise HTTPException(status_code=400, detail="No text provided")
        
        # Generate audio
        tts = gTTS(text=text, lang='en', slow=False)
        
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as mp3_file:
            mp3_filename = mp3_file.name
        
        try:
            tts.save(mp3_filename)
            audio = AudioSegment.from_mp3(mp3_filename)
            
            # Process audio
            audio = normalize(audio)
            audio = compress_dynamic_range(audio)
            audio = audio.set_frame_rate(44100).set_channels(2)
            audio = audio + 3
            
            # Calculate timing information
            duration_ms = len(audio)
            word_count = len(text.split())
            avg_word_duration = duration_ms / max(word_count, 1)
            
            # Export to bytes
            wav_io = io.BytesIO()
            audio.export(wav_io, format="wav")
            wav_io.seek(0)
            audio_bytes = wav_io.read()
            
            # Calculate amplitude envelope for mouth animation
            samples = np.array(audio.get_array_of_samples())
            
            # Downsample amplitude data for efficient transmission
            window_size = 1024
            envelope = []
            for i in range(0, len(samples), window_size):
                window = samples[i:i+window_size]
                envelope.append(float(np.abs(window).mean()))
            
            return {
                "success": True,
                "audio_base64": audio_bytes.hex(),
                "duration_ms": duration_ms,
                "word_count": word_count,
                "avg_word_duration_ms": avg_word_duration,
                "amplitude_envelope": envelope[:500],  # Limit size
                "sample_rate": 44100
            }
            
        finally:
            if os.path.exists(mp3_filename):
                os.unlink(mp3_filename)
                
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"TTS metadata error: {str(e)}"
        )

@app.post("/test_voice")
async def test_voice(data: dict = Body(...)):
    """Test endpoint for quick voice testing"""
    try:
        test_text = data.get("text", "Hello, I am KAIRA. Testing text to speech.")
        
        tts = gTTS(text=test_text, lang='en', slow=False)
        
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as mp3_file:
            mp3_filename = mp3_file.name
        
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav_file:
            wav_filename = wav_file.name
        
        try:
            tts.save(mp3_filename)
            audio = AudioSegment.from_mp3(mp3_filename)
            audio = normalize(audio)
            audio = audio.set_frame_rate(44100).set_channels(2)
            audio.export(wav_filename, format="wav")
            
            with open(wav_filename, 'rb') as f:
                audio_data = f.read()
            
            return Response(
                content=audio_data,
                media_type="audio/wav",
                headers={"Content-Disposition": "inline; filename=test.wav"}
            )
            
        finally:
            if os.path.exists(mp3_filename):
                os.unlink(mp3_filename)
            if os.path.exists(wav_filename):
                os.unlink(wav_filename)
                
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    print("Starting KAIRA Enhanced TTS Service...")
    print("Optimized for mouth animation and audio quality")
    uvicorn.run(
        "enhanced_tts_service:app",
        host="0.0.0.0",
        port=8004,
        reload=False,
        log_level="info"
    )