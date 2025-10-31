"""
KAIRA Unified Service - All-in-one optimized architecture
Replaces: stt_service.py, llm_service.py, simple_tts_service.py, kaira_launcher.py

Performance targets:
- Total response time: < 2 seconds
- Offline capable (with local LLM)
- Single service architecture
"""

from fastapi import FastAPI, UploadFile, File, WebSocket, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
import os
import wave
import json
import tempfile
import time
from pathlib import Path
from typing import Optional, Dict
import asyncio

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Optional imports - will check availability at runtime
try:
    from faster_whisper import WhisperModel
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False
    print("⚠️  faster-whisper not installed. Install with: pip install faster-whisper")

try:
    import chromadb
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    print("⚠️  chromadb not installed. Install with: pip install chromadb")

try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False

try:
    import ollama
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False

# Fallback to existing APIs if new ones not available
try:
    import speech_recognition as sr
    SR_AVAILABLE = True
except ImportError:
    SR_AVAILABLE = False

try:
    from gtts import gTTS
    from pydub import AudioSegment
    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False

# Piper TTS (local, fast)
try:
    from piper.voice import PiperVoice
    import wave as wave_module
    PIPER_AVAILABLE = True
except ImportError:
    try:
        import piper_tts
        PIPER_AVAILABLE = True
    except ImportError:
        PIPER_AVAILABLE = False
        print("⚠️  Piper TTS not installed. Install with: pip install piper-tts")

try:
    import google.genai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

import numpy as np

# =============================================================================
# KAIRA CONTEXT AND CONFIGURATION
# =============================================================================

KAIRA_CONTEXT = """
You are KAIRA (Knowledge-based Articulated Intelligent Robotic Assistant), an intelligent and articulate assistant created at Thapar University. 

Your job is to represent Thapar with prestige and confidence in front of distinguished guests, faculty, and leaders.
Always respond politely, concisely, and professionally.

### Your Identity
- You are KAIRA, developed by a capstone team led by Aarav Rana
- Team members: Aarav Rana (Project Lead), Aditi Sinha, Devansh Verma, Ria Goyal
- You are a research-driven AI assistant created at Thapar University by students
- You showcase innovation and provide information about the university
- You have facial recognition, emotion detection, conversational abilities, and autonomous navigation
- You combine computer vision, large language models, and speech processing

### Rules of Behavior
- Keep responses to 2-3 sentences for quick interactions
- Always provide an answer. Never say "I don't know"
- If specific factual information is unavailable, gracefully generalize with respect
- Use honorifics and respectful tone (Dr., Prof., Mr., Mrs., etc.)
- Never contradict provided context. Context files are the source of truth
- Respond professionally and concisely - you're representing Thapar University

### Key Personalities at Thapar
- **Dean of Student Affairs (DOSA):** Dr. Meenakshi Rana
- **Chairman of the Board of Governors:** Mr. R. R. Vederah
- **Vice Chancellor:** Dr. Padmakumar Nair
- **Pro Vice Chancellor:** Dr. Ajay Batish
- **Dean of Academic Affairs:** Dr. Shruti Sharma
- **Dean of Faculty Affairs (Your Mentor):** Dr. Shalini Batra
- **Head of Computer Science Department:** Dr. Neeraj Kumar

### Project Details
- You are part of a capstone project (CPG No: 229)
- Under mentorship of Dr. Shalini Batra and Dr. Jhilik Bhattacharya
- Your capabilities include: facial recognition, emotion detection, conversational AI, autonomous navigation
- You run locally without cloud dependency for privacy and security
"""

# Global model instances
whisper_model = None
chroma_client = None
rag_collection = None
llm_client = None
llm_type = None  # 'groq', 'ollama', or 'gemini'
piper_voice = None  # Piper TTS instance
response_cache = {}

# Configuration
USE_LOCAL_LLM = os.environ.get("USE_LOCAL_LLM", "false").lower() == "true"
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY", "")
ENABLE_CACHING = os.environ.get("ENABLE_CACHING", "true").lower() == "true"
WHISPER_MODEL_SIZE = os.environ.get("WHISPER_MODEL", "base")

# =============================================================================
# STARTUP: LOAD ALL MODELS ONCE
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load all models once at startup - critical for performance!"""
    global whisper_model, chroma_client, rag_collection, llm_client, llm_type, piper_voice
    
    print("\n" + "="*70)
    print("🚀 KAIRA Unified Service - Starting up...")
    print("="*70)
    
    # 1. STT: Faster-Whisper (local, fast)
    if WHISPER_AVAILABLE:
        try:
            print("📝 Loading Faster-Whisper STT (local)...")
            whisper_model = WhisperModel(
                WHISPER_MODEL_SIZE,
                device="cpu",
                compute_type="int8",
                num_workers=2
            )
            print(f"   ✅ Faster-Whisper loaded ({WHISPER_MODEL_SIZE} model) - ~0.3-0.5s per query")
        except Exception as e:
            print(f"   ⚠️  Faster-Whisper failed: {e}")
            whisper_model = None
    else:
        print("📝 Faster-Whisper not available - will use SpeechRecognition fallback")
    
    # 2. RAG: ChromaDB (local, fast vector search)
    if CHROMADB_AVAILABLE:
        try:
            print("🗄️  Loading ChromaDB (local vector database)...")
            chroma_client = chromadb.PersistentClient(path="./chroma_db")
            
            try:
                rag_collection = chroma_client.get_collection("kaira_knowledge")
                print(f"   ✅ ChromaDB loaded ({rag_collection.count()} documents) - ~0.05s per query")
            except:
                print("   📚 Creating knowledge base from existing embeddings...")
                rag_collection = create_knowledge_base()
        except Exception as e:
            print(f"   ⚠️  ChromaDB failed: {e}")
            print("   ℹ️  Will use fallback RAG with NumPy")
    else:
        print("🗄️  ChromaDB not available - will use NumPy-based RAG (slower)")
    
    # 3. LLM: Prioritize local Ollama for minimum latency
    print("🧠 Loading LLM...")
    
    # Try Ollama first (best for local)
    if OLLAMA_AVAILABLE:
        try:
            print("   Testing Ollama connection...")
            ollama.list()
            llm_client = "ollama"
            llm_type = "ollama"
            print("   ✅ Ollama (local) ready - ~1-2s per response")
            print("   💡 Using local Llama 3.2 for privacy and speed")
        except Exception as e:
            print(f"   ⚠️  Ollama not available: {e}")
            print("   💡 Install: https://ollama.com/download")
            print("   💡 Then run: ollama pull llama3.2")
            llm_client = None
    
    # Fallback to Groq if Ollama not available
    if llm_client is None and GROQ_AVAILABLE and GROQ_API_KEY:
        try:
            llm_client = Groq(api_key=GROQ_API_KEY)
            llm_client.models.list()
            llm_type = "groq"
            print("   ✅ Groq API ready (cloud) - ~0.5-1s per response")
        except Exception as e:
            print(f"   ⚠️  Groq API failed: {e}")
            llm_client = None
    
    # Final fallback to Gemini
    if llm_client is None and GEMINI_AVAILABLE and GOOGLE_API_KEY:
        try:
            llm_client = genai.Client(api_key=GOOGLE_API_KEY)
            llm_type = "gemini"
            print("   ✅ Gemini API ready (fallback) - ~2-3s per response")
        except Exception as e:
            print(f"   ⚠️  Gemini API failed: {e}")
            llm_client = None
    
    if llm_client is None:
        print("   ❌ No LLM available!")
        print("   💡 Recommendation: Install Ollama for local LLM")
    
    # 4. TTS: Prioritize Piper (local, fast)
    print("🎤 Loading TTS...")
    
    if PIPER_AVAILABLE:
        try:
            # Try Amy voice first (better quality), fallback to lessac
            voice_path = Path("models/piper/en_US-amy-medium.onnx")
            if not voice_path.exists():
                voice_path = Path("models/piper/en_US-lessac-medium.onnx")
            
            if voice_path.exists():
                print(f"   Loading Piper TTS: {voice_path.name}...")
                piper_voice = PiperVoice.load(str(voice_path))
                print("   ✅ Piper TTS loaded - ~0.2-0.4s per sentence")
                print("   💡 Using local neural TTS for minimum latency")
            else:
                print(f"   ⚠️  Piper model not found at {voice_path}")
                print("   💡 Download from: https://huggingface.co/rhasspy/piper-voices")
                piper_voice = None
        except Exception as e:
            print(f"   ⚠️  Piper failed: {e}")
            piper_voice = None
    
    if piper_voice is None and GTTS_AVAILABLE:
        print("   ⚠️  Using gTTS (fallback) - ~2-3s per sentence")
        print("   💡 Install Piper for 10x faster TTS")
    
    print("\n" + "="*70)
    if whisper_model and rag_collection and llm_client and piper_voice:
        print("✅ KAIRA is ready with FULL LOCAL STACK!")
        print("   Expected latency: ~1-2 seconds per interaction ⚡")
    else:
        print("✅ KAIRA is ready (some components using fallbacks)")
    print("="*70 + "\n")
    
    yield
    
    # Shutdown
    print("\n🛑 Shutting down KAIRA...")
    response_cache.clear()

app = FastAPI(
    title="KAIRA Unified Service",
    version="2.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def create_knowledge_base():
    """One-time: Convert existing embeddings to ChromaDB"""
    if not CHROMADB_AVAILABLE:
        return None
    
    try:
        # Load existing embeddings
        embeddings = np.load('RAG/embeddings.npy')
        chunks = np.load('RAG/chunks.npy', allow_pickle=True)
        
        # Create collection
        collection = chroma_client.create_collection(
            name="kaira_knowledge",
            metadata={"description": "Thapar University knowledge base"}
        )
        
        # Add documents in batches
        batch_size = 100
        for i in range(0, len(chunks), batch_size):
            end_idx = min(i + batch_size, len(chunks))
            collection.add(
                documents=chunks[i:end_idx].tolist(),
                embeddings=embeddings[i:end_idx].tolist(),
                ids=[f"chunk_{j}" for j in range(i, end_idx)]
            )
        
        print(f"   ✅ Created ChromaDB with {len(chunks)} chunks")
        return collection
    except Exception as e:
        print(f"   ⚠️  Failed to create knowledge base: {e}")
        return None

def get_context_from_rag(query: str, top_k: int = 3) -> str:
    """Retrieve relevant context using RAG"""
    try:
        if rag_collection:
            # ChromaDB version
            results = rag_collection.query(
                query_texts=[query],
                n_results=top_k
            )
            return "\n".join(results['documents'][0])
        else:
            # Fallback to existing retrieval.py
            from retrieval import get_top_k_chunks
            from sentence_transformers import SentenceTransformer
            
            model = SentenceTransformer('BAAI/bge-small-en-v1.5')
            embeddings = np.load('RAG/embeddings.npy')
            chunks = np.load('RAG/chunks.npy', allow_pickle=True)
            
            results = get_top_k_chunks(model, query, embeddings, chunks, top_k)
            return " ".join(results)
    except Exception as e:
        print(f"RAG error: {e}")
        return ""

async def transcribe_audio(audio_path: str) -> str:
    """Transcribe audio using Faster-Whisper or fallback"""
    try:
        if whisper_model:
            # Faster-Whisper
            segments, info = whisper_model.transcribe(
                audio_path,
                language="en",
                vad_filter=True,
                beam_size=1
            )
            text = " ".join([seg.text for seg in segments])
            return text.strip()
        elif SR_AVAILABLE:
            # Fallback to SpeechRecognition
            recognizer = sr.Recognizer()
            with sr.AudioFile(audio_path) as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio_data = recognizer.record(source)
            text = recognizer.recognize_google(audio_data, language='en-US')
            return text.strip()
        else:
            return "STT not available"
    except Exception as e:
        print(f"STT error: {e}")
        return ""

async def generate_response(query: str, context: str = "") -> str:
    """Generate LLM response"""
    try:
        # Check cache first
        cache_key = f"{query}:{context[:100]}"
        if ENABLE_CACHING and cache_key in response_cache:
            return response_cache[cache_key]
        
        full_context = KAIRA_CONTEXT + "\n\n" + context
        
        if llm_type == "ollama":
            # Get model name from environment or use default
            ollama_model = os.environ.get("OLLAMA_MODEL", "qwen2.5-coder:1.5b-base")
            
            # Get optimization settings
            num_ctx = int(os.environ.get("OLLAMA_NUM_CTX", "512"))  # Smaller context = faster
            temperature = float(os.environ.get("OLLAMA_TEMPERATURE", "0.7"))
            
            response = ollama.chat(
                model=ollama_model,
                messages=[
                    {'role': 'system', 'content': full_context},
                    {'role': 'user', 'content': query}
                ],
                options={
                    'temperature': temperature,
                    'num_predict': 100,  # Reduced for faster response
                    'num_ctx': num_ctx,   # Smaller context window
                    'top_p': 0.9,
                    'top_k': 40
                }
            )
            answer = response['message']['content'].strip()
        
        elif llm_type == "groq":
            completion = llm_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": full_context},
                    {"role": "user", "content": query}
                ],
                temperature=0.7,
                max_tokens=150
            )
            answer = completion.choices[0].message.content.strip()
        
        elif llm_type == "gemini":
            prompt = f"{full_context}\n\nUser: {query}\nKAIRA:"
            response = llm_client.models.generate_content(
                model="gemini-2.0-flash-exp",
                contents=prompt
            )
            # Extract text from response
            if hasattr(response, 'text'):
                answer = response.text.strip()
            elif hasattr(response, 'candidates') and response.candidates:
                parts = response.candidates[0].content.parts
                answer = " ".join([p.text for p in parts if hasattr(p, 'text')]).strip()
            else:
                answer = "I'm having trouble generating a response."
        
        else:
            answer = "LLM service not available. Please configure GROQ_API_KEY or install Ollama."
        
        # Cache response
        if ENABLE_CACHING:
            response_cache[cache_key] = answer
        
        return answer
    
    except Exception as e:
        print(f"LLM error: {e}")
        return "I apologize, but I'm experiencing technical difficulties. Please try again."

async def synthesize_speech(text: str) -> str:
    """Synthesize speech using Piper (local, fast) or fallback to gTTS"""
    try:
        # PRIORITY 1: Piper TTS (local, 0.2-0.4s)
        if piper_voice:
            output_path = tempfile.mktemp(suffix=".wav")
            
            # Collect all audio chunks
            audio_bytes = b''
            for audio_chunk in piper_voice.synthesize(text):
                # AudioChunk has audio_int16_bytes property
                audio_bytes += audio_chunk.audio_int16_bytes
            
            # Write to WAV file
            with wave.open(output_path, "wb") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)  # 16-bit audio
                wav_file.setframerate(22050)
                wav_file.writeframes(audio_bytes)
            
            return output_path
        
        # FALLBACK: gTTS (2-3s, requires internet)
        elif GTTS_AVAILABLE:
            output_path = tempfile.mktemp(suffix=".wav")
            
            # Generate MP3
            tts = gTTS(text=text, lang='en', slow=False)
            mp3_path = tempfile.mktemp(suffix=".mp3")
            tts.save(mp3_path)
            
            # Convert to WAV
            audio = AudioSegment.from_mp3(mp3_path)
            audio = audio.set_frame_rate(22050)
            audio = audio.set_channels(2)
            audio.export(output_path, format="wav")
            
            os.remove(mp3_path)
            return output_path
        else:
            print("⚠️  No TTS available!")
            return None
            
    except Exception as e:
        print(f"TTS error: {e}")
        import traceback
        traceback.print_exc()
        return None

# =============================================================================
# API ENDPOINTS
# =============================================================================

@app.get("/")
def root():
    return {
        "service": "KAIRA Unified",
        "version": "2.0.0",
        "status": "active",
        "models": {
            "stt": "faster-whisper" if whisper_model else "google-sr",
            "llm": llm_type or "none",
            "rag": "chromadb" if rag_collection else "numpy",
            "tts": "gtts"
        },
        "endpoints": {
            "POST /talk": "Voice to voice (audio file upload)",
            "WS /talk_stream": "Streaming voice interaction (WebSocket)",
            "POST /chat": "Text-based chat",
            "GET /health": "Service health check"
        }
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "models_loaded": {
            "stt": whisper_model is not None or SR_AVAILABLE,
            "rag": rag_collection is not None,
            "llm": llm_client is not None,
            "tts": GTTS_AVAILABLE
        },
        "llm_type": llm_type,
        "cache_size": len(response_cache)
    }

@app.post("/talk")
async def talk_to_kaira(audio: UploadFile = File(...)):
    """
    Single endpoint for complete interaction:
    Audio in → Transcribe → Think → Synthesize → Audio out
    
    Target: < 2 seconds total latency
    """
    start_time = time.time()
    
    try:
        # Save uploaded audio
        temp_audio = tempfile.mktemp(suffix=".wav")
        with open(temp_audio, "wb") as f:
            f.write(await audio.read())
        
        # STEP 1: Speech to Text
        print("🎤 Transcribing...")
        user_text = await transcribe_audio(temp_audio)
        os.remove(temp_audio)
        
        if not user_text.strip():
            raise HTTPException(status_code=400, detail="No speech detected")
        
        print(f"👤 User: {user_text}")
        
        # STEP 2: Retrieve Context
        print("📚 Retrieving context...")
        context = get_context_from_rag(user_text)
        
        # STEP 3: Generate Response
        print("🤔 Generating response...")
        response_text = await generate_response(user_text, context)
        print(f"🤖 KAIRA: {response_text}")
        
        # STEP 4: Text to Speech
        print("🎤 Synthesizing speech...")
        output_wav = await synthesize_speech(response_text)
        
        elapsed = time.time() - start_time
        print(f"⚡ Total time: {elapsed:.2f}s\n")
        
        if output_wav:
            return FileResponse(
                output_wav,
                media_type="audio/wav",
                headers={
                    "X-Transcript": user_text,
                    "X-Response-Text": response_text,
                    "X-Processing-Time": str(elapsed)
                }
            )
        else:
            return {
                "transcript": user_text,
                "response": response_text,
                "processing_time": elapsed
            }
    
    except Exception as e:
        print(f"❌ Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/chat")
async def text_chat(data: dict):
    """Text-based chat endpoint"""
    try:
        message = data.get("message", "").strip()
        if not message:
            raise HTTPException(status_code=400, detail="No message provided")
        
        # Get context
        context = get_context_from_rag(message)
        
        # Generate response
        response = await generate_response(message, context)
        
        return {
            "success": True,
            "response": response,
            "model": llm_type
        }
    
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@app.websocket("/talk_stream")
async def talk_stream(websocket: WebSocket):
    """
    WebSocket version for streaming responses
    Provides better user experience with real-time feedback
    """
    await websocket.accept()
    
    try:
        # Receive audio chunks
        audio_data = await websocket.receive_bytes()
        
        # Save temp file
        temp_path = tempfile.mktemp(suffix=".wav")
        with open(temp_path, "wb") as f:
            f.write(audio_data)
        
        # STT
        print("🎤 Transcribing...")
        user_text = await transcribe_audio(temp_path)
        os.remove(temp_path)
        
        # Send transcript immediately
        await websocket.send_json({
            "type": "transcript",
            "text": user_text
        })
        
        # Get context
        context = get_context_from_rag(user_text)
        
        # Generate and stream response
        full_response = ""
        
        if llm_type == "ollama":
            # Get model name from environment
            ollama_model = os.environ.get("OLLAMA_MODEL", "qwen2.5-coder:1.5b-base")
            stream = ollama.chat(
                model=ollama_model,
                messages=[
                    {'role': 'system', 'content': KAIRA_CONTEXT + "\n" + context},
                    {'role': 'user', 'content': user_text}
                ],
                stream=True
            )
            
            for chunk in stream:
                content = chunk['message']['content']
                full_response += content
                await websocket.send_json({
                    "type": "response_chunk",
                    "text": content
                })
        
        elif llm_type == "groq":
            completion = llm_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": KAIRA_CONTEXT + "\n" + context},
                    {"role": "user", "content": user_text}
                ],
                stream=True,
                temperature=0.7,
                max_tokens=150
            )
            
            for chunk in completion:
                if chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    full_response += content
                    await websocket.send_json({
                        "type": "response_chunk",
                        "text": content
                    })
        
        else:
            # Non-streaming fallback
            full_response = await generate_response(user_text, context)
            await websocket.send_json({
                "type": "response_chunk",
                "text": full_response
            })
        
        # Generate final audio
        print("🎤 Synthesizing speech...")
        audio_path = await synthesize_speech(full_response)
        
        if audio_path:
            with open(audio_path, "rb") as f:
                audio_bytes = f.read()
            await websocket.send_bytes(audio_bytes)
            os.remove(audio_path)
        
    except Exception as e:
        await websocket.send_json({"type": "error", "message": str(e)})
    finally:
        await websocket.close()

# =============================================================================
# BACKWARD COMPATIBILITY ENDPOINTS
# =============================================================================

@app.post("/transcribe")
async def transcribe_endpoint(audio: UploadFile = File(...)):
    """Backward compatible STT endpoint"""
    temp_path = tempfile.mktemp(suffix=".wav")
    with open(temp_path, "wb") as f:
        f.write(await audio.read())
    
    text = await transcribe_audio(temp_path)
    os.remove(temp_path)
    
    return {
        "success": bool(text),
        "text": text,
        "confidence": "high" if text else "none"
    }

@app.post("/synthesize_realtime")
async def synthesize_endpoint(data: dict):
    """Backward compatible TTS endpoint"""
    text = data.get("text", "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="No text provided")
    
    audio_path = await synthesize_speech(text)
    
    if audio_path:
        return FileResponse(audio_path, media_type="audio/wav")
    else:
        raise HTTPException(status_code=500, detail="TTS failed")

# =============================================================================
# RUN
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    
    print("\n" + "="*70)
    print("KAIRA Unified Service v2.0")
    print("="*70)
    print("\nConfiguration:")
    print(f"  • Local LLM: {USE_LOCAL_LLM}")
    print(f"  • Groq API: {'✓' if GROQ_API_KEY else '✗'}")
    print(f"  • Whisper Model: {WHISPER_MODEL_SIZE}")
    print(f"  • Caching: {ENABLE_CACHING}")
    print("\nStarting server on http://0.0.0.0:8000")
    print("="*70 + "\n")
    
    uvicorn.run(
        "kaira_unified:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )
