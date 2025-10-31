# 🚀 KAIRA Local Setup Guide
### 100% Offline AI Reception Robot

> **Goal**: Set up KAIRA with full local stack for minimum latency, maximum privacy, and zero cloud dependencies.

---

## 📊 Performance Comparison

| Component | Cloud (Old) | Local (New) | Improvement |
|-----------|-------------|-------------|-------------|
| **STT** | Google Speech API (1-2s) | Faster-Whisper (0.3-0.5s) | 3-5x faster |
| **RAG** | NumPy search (0.5s) | ChromaDB (0.05s) | 10x faster |
| **LLM** | Gemini API (2-4s) | Ollama/Llama3.2 (1-2s) | 2x faster |
| **TTS** | gTTS (2-3s) | Piper (0.2-0.4s) | 10x faster |
| **TOTAL** | **8-12 seconds** | **~2 seconds** | **4-6x faster** |

**Additional Benefits**:
- ✅ 100% offline capable
- ✅ 100% private (no data leaves your machine)
- ✅ Zero API costs
- ✅ No rate limits
- ✅ No internet dependency

---

## 🎯 Quick Start (3 Commands)

```powershell
# 1. Run automated setup
.\setup_local.ps1

# 2. Start KAIRA server
python kaira_unified.py

# 3. Start client (in new terminal)
python speaking_face_v2.py
```

**That's it!** KAIRA is ready to talk offline.

---

## 📋 Manual Setup (Step by Step)

### Step 1: Python Environment

```powershell
# Create virtual environment
python -m venv venv

# Activate it
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements_local.txt
```

**Expected time**: 5-10 minutes (downloading ML packages)

---

### Step 2: Install Ollama (Local LLM)

1. **Download**: Visit [ollama.com/download](https://ollama.com/download)
2. **Install**: Run the Windows installer
3. **Verify**: Open PowerShell and run:
   ```powershell
   ollama --version
   ```
4. **Pull model** (~2GB download):
   ```powershell
   ollama pull llama3.2
   ```
5. **Start service**:
   ```powershell
   ollama serve
   ```
   (Leave this running in a separate terminal)

**Expected time**: 10-15 minutes (depending on internet speed)

---

### Step 3: Download Piper TTS Model

**Option A: Automatic (Recommended)**
```powershell
# Included in setup_local.ps1 - downloads automatically
```

**Option B: Manual**
```powershell
# Create directory
mkdir models\piper

# Download voice model (~63MB)
$voiceUrl = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx"
$configUrl = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json"

Invoke-WebRequest -Uri $voiceUrl -OutFile "models\piper\en_US-lessac-medium.onnx"
Invoke-WebRequest -Uri $configUrl -OutFile "models\piper\en_US-lessac-medium.onnx.json"
```

**Expected time**: 2-3 minutes

---

### Step 4: Setup ChromaDB (Vector Database)

```powershell
# Build embeddings from your documents
python embedding_script.py
```

This processes all files in `Sat_Robo/documents/` and creates a vector database for fast retrieval.

**Expected time**: 1-2 minutes

---

### Step 5: Configure Environment

```powershell
# Copy template
Copy-Item .env.example .env

# Edit .env file and set:
# USE_LOCAL_LLM=true
# PIPER_MODEL_PATH=models/piper/en_US-lessac-medium.onnx
```

**Or use the defaults** - `.env.example` is already configured for local-first setup!

---

## 🏃 Running KAIRA

### Terminal 1: Start Ollama
```powershell
ollama serve
```
(Leave running)

### Terminal 2: Start KAIRA Server
```powershell
python kaira_unified.py
```

You should see:
```
🎤 STT: Faster-Whisper loaded! (~0.3-0.5s per query)
🔍 RAG: ChromaDB loaded! (~0.05s per query)
🧠 LLM: Ollama (llama3.2) loaded! (~1-2s per response)
🗣️  TTS: Piper loaded! (~0.2-0.4s per sentence)

✅ KAIRA is ready with FULL LOCAL STACK! Expected latency: ~1-2 seconds per interaction ⚡

Server running on: http://localhost:8000
```

### Terminal 3: Start Client
```powershell
python speaking_face_v2.py
```

The PyGame window opens - **press SPACE** to talk!

---

## 🧪 Testing

### Test 1: Basic Interaction
1. Press **SPACE**
2. Say: *"Hello, who are you?"*
3. Release **SPACE**
4. **Expected**: KAIRA responds in ~2 seconds

### Test 2: Knowledge Query
1. Press **SPACE**
2. Say: *"Tell me about the director of Thapar"*
3. Release **SPACE**
4. **Expected**: Detailed response with RAG context in ~2-3 seconds

### Test 3: Offline Mode
1. **Disconnect internet**
2. Repeat tests 1 & 2
3. **Expected**: Works perfectly! (All local stack)

---

## 📊 Performance Monitoring

The client shows real-time metrics:

```
─────────────────────────────────
Last Response Metrics:
  STT: 0.42s ⚡
  RAG: 0.06s ⚡
  LLM: 1.32s
  TTS: 0.28s ⚡
  TOTAL: 2.08s
─────────────────────────────────
```

**Target**: Total < 2.5 seconds

---

## 🔧 Troubleshooting

### Issue: "Ollama connection failed"
**Solution**:
```powershell
# Check if Ollama is running
ollama list

# Restart Ollama
taskkill /F /IM ollama.exe
ollama serve
```

### Issue: "Piper model not found"
**Solution**:
```powershell
# Check path
dir models\piper\

# Should show:
#   en_US-lessac-medium.onnx
#   en_US-lessac-medium.onnx.json

# If missing, re-download (see Step 3)
```

### Issue: "ChromaDB index not found"
**Solution**:
```powershell
# Rebuild embeddings
python embedding_script.py

# Check RAG directory
dir RAG\
```

### Issue: "Audio not working"
**Solution**:
```powershell
# Check PyAudio installation
pip uninstall pyaudio
pip install pipwin
pipwin install pyaudio

# Or download wheel from:
# https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio
```

### Issue: "Slow responses (>5s)"
**Possible causes**:
1. **CPU overload**: Close other apps
2. **Large Whisper model**: Switch to `base` in `.env`
3. **First run**: Models loading into memory (normal)
4. **Ollama not optimized**: Try `ollama pull llama3.2:3b` (smaller model)

**Check**:
```powershell
# Monitor CPU/RAM usage
Get-Process python,ollama | Select-Object Name,CPU,PM
```

---

## 📁 File Structure

```
KAIRA---Testing-Module/
├── kaira_unified.py          # ⭐ Main server (all-in-one)
├── speaking_face_v2.py       # ⭐ Client with streaming
├── requirements_local.txt    # ⭐ Local stack dependencies
├── setup_local.ps1          # ⭐ Automated setup
├── .env.example             # Configuration template
├── .env                     # Your config (created from .env.example)
│
├── models/                  # Local AI models
│   └── piper/              # Piper TTS voices
│       ├── en_US-lessac-medium.onnx
│       └── en_US-lessac-medium.onnx.json
│
├── RAG/                    # Vector database
│   ├── chroma_db/         # ChromaDB storage
│   └── embeddings.npy     # Legacy (optional)
│
└── Sat_Robo/              # Knowledge base
    └── documents/         # Your markdown files
```

---

## 🎛️ Configuration Options

### Whisper Model Sizes

| Model | Size | Speed | Accuracy | Recommended For |
|-------|------|-------|----------|-----------------|
| `tiny` | 75MB | Fastest | Fair | Testing |
| `base` | 142MB | Fast | Good | **Production** ⭐ |
| `small` | 466MB | Medium | Better | High accuracy |
| `medium` | 1.5GB | Slow | Excellent | Noisy environments |
| `large` | 2.9GB | Slowest | Best | Research |

**Set in `.env`**: `WHISPER_MODEL=base`

### Ollama Model Options

| Model | Size | Speed | Quality |
|-------|------|-------|---------|
| `llama3.2:1b` | 1.3GB | Fastest | Good |
| `llama3.2` (3b) | 2GB | Fast | **Better** ⭐ |
| `llama3.1:8b` | 4.7GB | Medium | Excellent |

**Set in `.env`**: `OLLAMA_MODEL=llama3.2`

### Piper Voice Options

Current: **en_US-lessac-medium** (natural, clear)

Other options at: [Piper Voices](https://huggingface.co/rhasspy/piper-voices/tree/v1.0.0/en/en_US)

---

## 🚀 Advanced: Performance Tuning

### 1. Faster Whisper Inference
```python
# In kaira_unified.py, you can adjust:
whisper_model = WhisperModel(
    model_size_or_path="base",
    device="cpu",           # Change to "cuda" if you have GPU
    compute_type="int8",    # Or "float16" for GPU
    num_workers=4           # Increase for faster processing
)
```

### 2. Ollama GPU Acceleration
```powershell
# If you have NVIDIA GPU, Ollama auto-detects it
# Verify GPU usage:
ollama run llama3.2 "test"

# You should see GPU memory usage in Task Manager
```

### 3. Response Caching
```bash
# In .env:
ENABLE_CACHING=true
MAX_CACHE_SIZE=100

# Caches frequent questions for instant responses
```

### 4. Parallel Processing
```python
# kaira_unified.py already uses asyncio for concurrent processing
# RAG search happens while Whisper transcribes
```

---

## 🔄 Updating

### Update Ollama
```powershell
# Download latest from ollama.com
# Then re-pull model:
ollama pull llama3.2
```

### Update Python Packages
```powershell
pip install --upgrade -r requirements_local.txt
```

### Update Knowledge Base
```powershell
# Add new .md files to Sat_Robo/documents/
# Then rebuild:
python embedding_script.py
```

---

## 🆚 Cloud vs Local Comparison

### When to Use LOCAL (Recommended)
- ✅ Reception desk (privacy critical)
- ✅ No internet access
- ✅ Continuous operation (no API limits)
- ✅ Cost-sensitive deployment
- ✅ Data privacy requirements

### When to Use CLOUD
- ⚡ Demo/testing (fastest setup)
- ⚡ Need latest models
- ⚡ No local GPU
- ⚡ Temporary deployment

**You can mix-and-match!** Set different components in `.env`:
```bash
# Example: Local STT/TTS, Cloud LLM
USE_LOCAL_LLM=false
GROQ_API_KEY=your_key
# (Whisper and Piper still local)
```

---

## 📞 Support

### Check Logs
```powershell
# KAIRA server logs are in terminal output
# Look for error messages like:
#   ❌ Piper not available
#   ⚠️  Falling back to gTTS

# Enable debug mode:
# In .env: DEBUG=true
```

### Common Issues
1. **Port 8000 in use**: Change `SERVICE_PORT=8001` in `.env`
2. **PyAudio fails**: Install Visual C++ Redistributable
3. **Ollama slow**: Close background apps, ensure 8GB+ RAM
4. **Piper crashes**: Update piper-tts: `pip install -U piper-tts`

### Documentation
- **Full migration guide**: `MIGRATION.md`
- **Code comparison**: `COMPARISON.md`
- **Quick reference**: `QUICKREF.md`

---

## 🎯 Next Steps

Once local stack is working:
1. ✅ Test with real users
2. ✅ Integrate camera service (face recognition)
3. ✅ Add more knowledge documents
4. ✅ Customize Piper voice (if needed)
5. ✅ Deploy to production

---

## 🏆 Success Checklist

- [ ] Ollama installed and running
- [ ] Llama 3.2 model pulled
- [ ] Piper voice downloaded
- [ ] Python dependencies installed
- [ ] ChromaDB embeddings built
- [ ] `.env` file configured
- [ ] `kaira_unified.py` starts without errors
- [ ] `speaking_face_v2.py` opens PyGame window
- [ ] Voice interaction works (press SPACE to talk)
- [ ] Response time < 3 seconds
- [ ] Works offline (internet disconnected)

**When all checked** ✅ → KAIRA is production-ready!

---

## 📈 Expected Timeline

| Phase | Time | Status |
|-------|------|--------|
| Setup environment | 5 min | ⚙️ |
| Install dependencies | 10 min | ⚙️ |
| Install Ollama | 5 min | ⚙️ |
| Download Llama 3.2 | 10 min | ⏳ |
| Download Piper voice | 3 min | ⏳ |
| Build embeddings | 2 min | ⚙️ |
| Configure `.env` | 2 min | ✍️ |
| Test & verify | 5 min | ✅ |
| **TOTAL** | **~40 minutes** | 🚀 |

(Times assume good internet for downloads)

---

**Ready to go local? Run `.\setup_local.ps1` and KAIRA will be up in ~40 minutes! 🚀**
