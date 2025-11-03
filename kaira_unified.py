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

# Kokoro TTS (lightweight, fast, high-quality - PRIORITY!)
try:
    import kokoro_onnx
    KOKORO_AVAILABLE = True
except ImportError:
    KOKORO_AVAILABLE = False
    print("⚠️  Kokoro TTS not installed. Install with: pip install kokoro-onnx")

# Edge-TTS (Microsoft neural voices - HIGH QUALITY, fast)
try:
    import edge_tts
    import subprocess
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False
    print("⚠️  Edge-TTS not installed. Install with: pip install edge-tts")

# Piper TTS (local, fast - FALLBACK)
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
kokoro_tts = None  # Kokoro TTS instance
edge_tts_voice = None  # Edge-TTS voice name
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
    global whisper_model, chroma_client, rag_collection, llm_client, llm_type, kokoro_tts, edge_tts_voice, piper_voice
    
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
    
    # 4. TTS: Prioritize Kokoro (lightweight, fast, high-quality!)
    print("🎤 Loading TTS...")
    
    kokoro_tts = None
    edge_tts_voice = None
    
    # PRIORITY 1: Edge-TTS (Microsoft neural voices - FASTEST & HIGH QUALITY!)
    if EDGE_TTS_AVAILABLE:
        try:
            print("   Initializing Edge-TTS (Microsoft neural voice)...")
            # Friendly & Expressive voices:
            # en-US-JennyNeural - Warm, friendly, conversational (BEST for assistant!)
            # en-US-SaraNeural - Emotional, expressive, youthful
            # en-US-AriaNeural - Professional, clear (less expressive)
            edge_tts_voice = "en-US-JennyNeural"  # Warm, friendly, conversational
            print("   ✅ Edge-TTS ready - High quality synthesis (~0.3-0.7s)")
            print("   💡 Using Jenny Neural - Friendly & expressive voice")
            piper_voice = "edge-tts"  # Flag to indicate Edge-TTS is active
        except Exception as e:
            print(f"   ⚠️  Edge-TTS failed: {e}")
            edge_tts_voice = None
    
    # PRIORITY 2: Kokoro TTS (fallback if no internet)
    if edge_tts_voice is None and KOKORO_AVAILABLE:
        try:
            print("   Initializing Kokoro TTS (lightweight neural voice)...")
            kokoro_tts = kokoro_onnx.Kokoro("kokoro-v1.0.onnx", "voices-v1.0.bin")
            print("   ✅ Kokoro TTS ready - Fast & high-quality synthesis (~0.3-0.5s)")
            print("   💡 Using Kokoro neural voice for premium quality")
            piper_voice = "kokoro"  # Flag to indicate Kokoro is active
        except Exception as e:
            print(f"   ⚠️  Kokoro TTS failed: {e}")
            kokoro_tts = None
    
    # PRIORITY 3: Piper if Edge-TTS and Kokoro not available
    if edge_tts_voice is None and kokoro_tts is None and PIPER_AVAILABLE:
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
    
    if edge_tts_voice is None and kokoro_tts is None and piper_voice is None and GTTS_AVAILABLE:
        print("   ⚠️  Using gTTS (fallback) - ~2-3s per sentence")
        print("   💡 Install Edge-TTS for better quality: pip install edge-tts")
    
    print("\n" + "="*70)
    if whisper_model and rag_collection and llm_client and (edge_tts_voice or kokoro_tts or piper_voice):
        print("✅ KAIRA is ready with FULL LOCAL STACK!")
        if edge_tts_voice:
            print("   Expected latency: ~1-2 seconds per interaction ⚡⚡")
            print("   Voice quality: PREMIUM (Microsoft Edge-TTS) 🎙️✨")
        elif kokoro_tts:
            print("   Expected latency: ~1-2 seconds per interaction ⚡⚡")
            print("   Voice quality: HIGH (Kokoro neural) 🎙️✨")
        else:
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
            ollama_model = os.environ.get("OLLAMA_MODEL", "llama3.2:1b")
            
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
                    'num_predict': 80,  # Reduced for faster response (was 100)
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
    """Synthesize speech using Edge-TTS (fastest, premium), Kokoro, Piper, or fallback to gTTS"""
    try:
        # PRIORITY 1: Edge-TTS (Microsoft neural voice - FASTEST & PREMIUM ~0.3-0.7s!)
        if edge_tts_voice:
            mp3_path = os.path.join(tempfile.gettempdir(), f"kaira_speech_{int(time.time()*1000)}.mp3")
            wav_path = mp3_path.replace(".mp3", ".wav")
            
            # Generate speech with Edge-TTS with expressive settings
            # rate: +5% (slightly faster, more energetic)
            # pitch: +2Hz (slightly higher, friendlier)
            communicate = edge_tts.Communicate(
                text, 
                edge_tts_voice, 
                rate="+5%",      # Slightly faster for energy
                pitch="+2Hz"     # Slightly higher for friendliness
            )
            await communicate.save(mp3_path)
            
            # Convert MP3 to WAV using pydub (no ffmpeg needed!)
            try:
                from pydub import AudioSegment
                audio = AudioSegment.from_mp3(mp3_path)
                audio = audio.set_frame_rate(22050)
                audio = audio.set_channels(1)  # Mono for smaller file
                audio.export(wav_path, format="wav")
                
                # Clean up MP3
                if os.path.exists(mp3_path):
                    os.remove(mp3_path)
                
                if os.path.exists(wav_path):
                    print(f"   ✅ Edge-TTS audio saved: {wav_path}")
                    return wav_path
            except Exception as e:
                print(f"   ⚠️  Audio conversion failed: {e}")
                if os.path.exists(mp3_path):
                    os.remove(mp3_path)
        
        # PRIORITY 2: Kokoro TTS (lightweight, fast, high-quality ~0.3-0.5s!)
        elif kokoro_tts:
            output_path = os.path.join(tempfile.gettempdir(), f"kaira_speech_{int(time.time()*1000)}.wav")
            
            # Generate speech with Kokoro (returns numpy array and sample rate)
            samples, sample_rate = kokoro_tts.create(text, voice='af_sky', speed=1.1, lang='en-us')  # Slightly faster
            
            # Convert float32 samples to int16 for WAV
            samples_int16 = (samples * 32767).astype(np.int16)
            
            # Save as WAV file using wave module
            with wave.open(output_path, 'wb') as wav_file:
                wav_file.setnchannels(1)  # Mono
                wav_file.setsampwidth(2)  # 16-bit
                wav_file.setframerate(sample_rate)
                wav_file.writeframes(samples_int16.tobytes())
            
            if os.path.exists(output_path):
                print(f"   ✅ Kokoro audio saved: {output_path}")
                return output_path
        
        # PRIORITY 3: Piper TTS (local, 0.2-0.4s)
        elif piper_voice and piper_voice != "pyttsx3" and piper_voice != "edge-tts" and piper_voice != "kokoro":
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
        t0 = time.time()
        temp_audio = tempfile.mktemp(suffix=".wav")
        with open(temp_audio, "wb") as f:
            f.write(await audio.read())
        print(f"📁 File save: {time.time() - t0:.3f}s")
        
        # STEP 1: Speech to Text
        t1 = time.time()
        print("🎤 Transcribing...")
        user_text = await transcribe_audio(temp_audio)
        os.remove(temp_audio)
        stt_time = time.time() - t1
        print(f"   STT took: {stt_time:.3f}s")
        
        if not user_text.strip():
            raise HTTPException(status_code=400, detail="No speech detected")
        
        print(f"👤 User: {user_text}")
        
        # STEP 2: Retrieve Context
        t2 = time.time()
        print("📚 Retrieving context...")
        context = get_context_from_rag(user_text)
        rag_time = time.time() - t2
        print(f"   RAG took: {rag_time:.3f}s")
        
        # STEP 3: Generate Response
        t3 = time.time()
        print("🤔 Generating response...")
        response_text = await generate_response(user_text, context)
        llm_time = time.time() - t3
        print(f"🤖 KAIRA: {response_text}")
        print(f"   LLM took: {llm_time:.3f}s")
        
        # STEP 4: Text to Speech
        t4 = time.time()
        print("🎤 Synthesizing speech...")
        output_wav = await synthesize_speech(response_text)
        tts_time = time.time() - t4
        print(f"   TTS took: {tts_time:.3f}s")
        
        elapsed = time.time() - start_time
        print(f"⚡ Total: {elapsed:.2f}s [STT:{stt_time:.2f}s + RAG:{rag_time:.2f}s + LLM:{llm_time:.2f}s + TTS:{tts_time:.2f}s]\n")
        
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

@app.post("/synthesize_realtime")
async def synthesize_realtime(data: dict):
    """Fast TTS endpoint for streaming chunks"""
    try:
        text = data.get("text", "").strip()
        if not text:
            raise HTTPException(status_code=400, detail="No text provided")
        
        # Quick synthesis with Kokoro
        output_wav = await synthesize_speech(text)
        
        if output_wav and os.path.exists(output_wav):
            return FileResponse(
                output_wav,
                media_type="audio/wav",
                headers={"Content-Disposition": "inline"}
            )
        else:
            raise HTTPException(status_code=500, detail="TTS failed")
    
    except Exception as e:
        print(f"❌ TTS endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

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
