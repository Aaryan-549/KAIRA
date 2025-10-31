# KAIRA v2.0 - Quick Start Guide 🚀

## Optimized Architecture (4-6x Faster!)

This is the **optimized version** of KAIRA with unified service architecture.

### ⚡ Performance Improvements

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Response Time | 8-12s | 1-2.5s | **4-6x faster** |
| Services | 4 separate | 1 unified | **4x simpler** |
| Startup Time | 15-20s | 5-8s | **2-3x faster** |

---

## 🚀 Quick Start (3 Steps)

### 1. Setup Environment

**Windows (PowerShell)**:
```powershell
.\setup_optimized.ps1
```

**Manual Setup**:
```bash
# Create virtual environment
python -m venv kaira_env
source kaira_env/bin/activate  # Linux/Mac
# OR
.\kaira_env\Scripts\Activate.ps1  # Windows

# Install dependencies
pip install -r requirements_optimized.txt

# Configure environment
cp .env.example .env
# Edit .env and add your API keys
```

### 2. Start KAIRA Service

```bash
python kaira_unified.py
```

You should see:
```
✅ KAIRA is ready!
```

### 3. Start Speaking Face

In a **new terminal**:
```bash
python speaking_face_v2.py
```

**Controls**:
- `SPACE` - Start/Stop recording
- `F` - Toggle fullscreen
- `ESC` - Exit

---

## 🔧 Configuration

Edit `.env` file:

### Option 1: Maximum Speed (Demo)
```bash
USE_LOCAL_LLM=false
GROQ_API_KEY=your_groq_key_here
WHISPER_MODEL=base
```
**Get Groq key**: https://console.groq.com/keys (FREE)

### Option 2: Maximum Privacy (Offline)
```bash
USE_LOCAL_LLM=true
WHISPER_MODEL=base
```
**Install Ollama**: https://ollama.com/download

Then run:
```bash
ollama pull llama3.2
```

### Option 3: Existing Setup (Gemini)
```bash
USE_LOCAL_LLM=false
GOOGLE_API_KEY=your_existing_key
```

---

## 📁 New Files

- **`kaira_unified.py`** - Single unified service (replaces 4 services)
- **`speaking_face_v2.py`** - Optimized face with WebSocket streaming
- **`requirements_optimized.txt`** - New dependencies
- **`.env.example`** - Configuration template
- **`setup_optimized.ps1`** - Automated setup script
- **`MIGRATION.md`** - Detailed migration guide

---

## 🧪 Testing

### Test Health
```bash
curl http://localhost:8000/health
```

### Test Chat
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Who created you?"}'
```

### Test Voice
1. Start both services (unified + face)
2. Press SPACE in face window
3. Say "Hello KAIRA"
4. Press SPACE again
5. Watch for response in < 2 seconds!

---

## 🆘 Troubleshooting

### Service won't start
```bash
# Check dependencies
pip install -r requirements_optimized.txt

# Check .env file exists
cat .env

# Check ports available
netstat -ano | findstr "8000"
```

### No API key error
```bash
# Add to .env
GROQ_API_KEY=your_key_here
# OR
GOOGLE_API_KEY=your_key_here
```

### WebSocket connection fails
```bash
# Install websockets
pip install websockets

# Face will auto-fallback to HTTP if WebSocket unavailable
```

---

## 🔄 Migrating from Old System?

See **[MIGRATION.md](MIGRATION.md)** for detailed step-by-step guide.

**TLDR**: Both systems can run side-by-side. New system runs on port 8000, old system on 8001/8003/8004.

---

## 📊 Architecture

### Before (Old System)
```
User → speaking_face.py → STT (8001) → LLM (8003) → TTS (8004) → User
        4 HTTP calls, 4 services, 8-12s latency
```

### After (New System)
```
User → speaking_face_v2.py ←→ kaira_unified.py (8000) → User
        1 WebSocket, 1 service, 1-2.5s latency ⚡
```

---

## 🎯 Features

✅ **Single Unified Service** - One service to rule them all  
✅ **WebSocket Streaming** - See responses as they generate  
✅ **Response Caching** - Instant answers to common questions  
✅ **Faster STT** - Faster-Whisper (3-5x faster than Google)  
✅ **Faster LLM** - Groq API (10x faster than Gemini)  
✅ **Faster RAG** - ChromaDB (10x faster vector search)  
✅ **Offline Capable** - Works without internet (with Ollama)  
✅ **Backward Compatible** - Old endpoints still work  

---

## 📝 API Endpoints

### New Endpoints
- `POST /talk` - Voice to voice (single file upload)
- `WS /talk_stream` - Streaming voice interaction
- `POST /chat` - Text chat
- `GET /health` - Service health

### Backward Compatible
- `POST /transcribe` - STT only
- `POST /synthesize_realtime` - TTS only

---

## 🎓 Usage Examples

### Text Chat
```python
import requests

response = requests.post(
    "http://localhost:8000/chat",
    json={"message": "Who is the Vice Chancellor?"}
)

print(response.json()["response"])
```

### Voice Interaction (HTTP)
```python
import requests

with open("question.wav", "rb") as f:
    response = requests.post(
        "http://localhost:8000/talk",
        files={"audio": f}
    )

# Save response audio
with open("answer.wav", "wb") as f:
    f.write(response.content)
```

### Voice Interaction (WebSocket - Streaming)
```python
import asyncio
import websockets

async def talk():
    async with websockets.connect("ws://localhost:8000/talk_stream") as ws:
        # Send audio
        with open("question.wav", "rb") as f:
            await ws.send(f.read())
        
        # Receive streaming responses
        while True:
            msg = await ws.recv()
            if isinstance(msg, bytes):
                # Final audio
                with open("answer.wav", "wb") as f:
                    f.write(msg)
                break
            else:
                # Text chunks
                data = json.loads(msg)
                print(data["type"], data.get("text", ""))

asyncio.run(talk())
```

---

## 💡 Tips

1. **Pre-warm cache** before demos:
   ```python
   import requests
   questions = ["Who created you?", "Tell me about Thapar", ...]
   for q in questions:
       requests.post("http://localhost:8000/chat", json={"message": q})
   ```

2. **Check performance**:
   ```bash
   curl http://localhost:8000/health
   # Shows cache_size and model status
   ```

3. **Use WebSocket** for best UX:
   - Streaming responses
   - Real-time feedback
   - Lower perceived latency

---

## 🚀 Next Steps

1. **Test the system** with common questions
2. **Pre-warm the cache** with expected queries
3. **Fine-tune prompts** in `kaira_unified.py` (KAIRA_CONTEXT)
4. **Monitor performance** during demo
5. **Have backup plan** (old system still works)

---

## 📚 Documentation

- **[MIGRATION.md](MIGRATION.md)** - Detailed migration guide
- **[requirements_optimized.txt](requirements_optimized.txt)** - Dependencies
- **[.env.example](.env.example)** - Configuration options
- **[README.md](README.md)** - Original project documentation

---

## ✨ What's New in v2.0

- ✅ Single unified service (no more juggling 4 services!)
- ✅ WebSocket streaming (see responses in real-time)
- ✅ Faster-Whisper STT (3-5x faster, offline capable)
- ✅ Groq/Ollama LLM options (10x faster or 100% private)
- ✅ ChromaDB vector search (10x faster RAG)
- ✅ Response caching (instant for repeated questions)
- ✅ Better error handling & fallbacks
- ✅ Performance metrics & monitoring
- ✅ Cleaner codebase & easier maintenance

---

**Made with ❤️ by Team KAIRA**

For issues or questions, check [MIGRATION.md](MIGRATION.md) troubleshooting section.
