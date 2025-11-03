# 🚀 KAIRA - Complete Workflow Guide

## **New PC Setup → Running KAIRA (Complete Flow)**

---

## **📥 Step 1: Initial Setup (One-time)**

### **Clone the Repository**
```powershell
git clone https://github.com/Aaryan-549/KAIRA.git
cd KAIRA
```

### **Run Complete Setup**
```powershell
.\setup_complete.ps1
```

**What this does:**
- ✅ Creates Python virtual environment
- ✅ Installs all Python packages
- ✅ Downloads and installs Ollama
- ✅ Downloads Llama 3.2 model (~1.3GB)
- ✅ Downloads Kokoro TTS (~360MB)
- ✅ Downloads Piper TTS (~100MB)
- ✅ Auto-detects GPU and configures settings
- ✅ Creates `.env` configuration file
- ✅ Creates startup/stop scripts

**Time:** 10-15 minutes  
**Downloads:** ~2-3GB

---

## **🎮 Step 2: Start KAIRA (Every time)**

### **Option A: Start Everything Automatically** ⭐ RECOMMENDED

```powershell
.\start_all.ps1
```
or
```batch
.\start_all.bat
```

**This automatically starts:**
1. 🔧 Ollama Service (background)
2. 🌐 Backend API Server (http://localhost:8000)
3. 🎨 Pygame Voice Interface (animated face window)

**All 3 services start in separate windows!**

---

### **Option B: Start Manually (if you prefer control)**

**Terminal 1 - Backend Server:**
```powershell
.\start_server.bat
```

**Terminal 2 - Voice Interface:**
```powershell
.\start_voice.bat
```

---

## **💬 Step 3: Talk to KAIRA**

1. **Wait** for the Pygame window to appear
2. **Press SPACE BAR** to start listening
3. **Speak** your question
4. KAIRA will **respond with voice!**

---

## **🛑 Step 4: Stop KAIRA**

### **Stop All Services:**
```powershell
.\stop_all.ps1
```

This cleanly shuts down:
- ✅ Backend server
- ✅ Voice interface
- ✅ Ollama service

**Or manually close all terminal windows**

---

## **📋 Quick Reference**

### **Startup Scripts:**

| Script | What it does |
|--------|--------------|
| `start_all.ps1` / `.bat` | Starts all 3 services automatically ⭐ |
| `start_server.bat` | Backend API only |
| `start_voice.bat` | Voice interface only |
| `start_frontend.bat` | React frontend only |
| `stop_all.ps1` | Stops all services |

---

## **🔧 Configuration**

All settings are in `.env` file (auto-created by setup):

```env
# LLM
USE_OLLAMA=true
OLLAMA_MODEL=llama3.2:1b

# STT
WHISPER_MODEL=base.en
WHISPER_DEVICE=cuda    # or cpu

# TTS
USE_EDGE_TTS=true
EDGE_TTS_VOICE=en-US-JennyNeural
```

---

## **🎮 GPU Users (RTX 4090 etc.)**

The setup script **auto-detects** your GPU and configures:
- ✅ CUDA-enabled PyTorch
- ✅ GPU-accelerated Whisper
- ✅ Optimized settings in `.env`

**Expected performance with RTX 4090:**
- **Total latency: 1.2-1.8 seconds** 🚀
- **60-70% faster** than CPU

See [GPU_OPTIMIZATION.md](GPU_OPTIMIZATION.md) for details.

---

## **📊 System Architecture**

```
┌─────────────────────────────────────┐
│  User speaks → Pygame Interface    │
│  (kaira_voice_simple.py)            │
└──────────────┬──────────────────────┘
               │ HTTP Request
               ↓
┌─────────────────────────────────────┐
│  Backend Server (Port 8000)         │
│  (kaira_unified.py)                 │
│  ┌─────────────────────────────┐   │
│  │ 1. Whisper STT              │   │
│  │ 2. RAG Search (ChromaDB)    │   │
│  │ 3. Llama LLM (Ollama)       │   │
│  │ 4. Edge-TTS/Kokoro/Piper    │   │
│  └─────────────────────────────┘   │
└──────────────┬──────────────────────┘
               │ Audio Response
               ↓
┌─────────────────────────────────────┐
│  KAIRA speaks → Pygame plays audio │
└─────────────────────────────────────┘
```

---

## **⚡ Performance Expectations**

### **CPU Only (i7/i9):**
| Stage | Time |
|-------|------|
| Speech-to-Text | 0.8-1.2s |
| RAG Search | 0.1s |
| LLM Response | 1.5-2.5s |
| TTS Synthesis | 0.3-0.7s |
| **Total** | **2.7-4.5s** |

### **With RTX 4090:**
| Stage | Time |
|-------|------|
| Speech-to-Text | 0.2-0.4s ⚡ |
| RAG Search | 0.05s |
| LLM Response | 0.8-1.5s ⚡ |
| TTS Synthesis | 0.3-0.7s |
| **Total** | **1.3-2.6s** 🚀 |

---

## **🐛 Troubleshooting**

### **Setup Issues:**

**"Python not found"**
```powershell
# Install Python 3.10 or 3.11 from:
# https://www.python.org/downloads/
# Make sure "Add to PATH" is checked
```

**"Ollama not found"**
```powershell
# Download and install from:
# https://ollama.com/download
```

**"GPU not detected"**
```powershell
# Install CUDA Toolkit 12.1:
# https://developer.nvidia.com/cuda-downloads
# Verify: nvidia-smi
```

---

### **Runtime Issues:**

**"Port 8000 already in use"**
- Edit `.env` → `SERVER_PORT=8001`

**"Audio not working"**
```powershell
# Reinstall PyAudio
pip uninstall pyaudio
pip install pyaudio
```

**"Pygame window not opening"**
```powershell
# Reinstall Pygame
pip uninstall pygame
pip install pygame
```

**"Ollama connection error"**
```powershell
# Restart Ollama
.\stop_all.ps1
.\start_all.ps1
```

---

## **📁 File Structure**

```
KAIRA---Testing-Module/
├── 🚀 setup_complete.ps1      # Run this first (one-time)
├── ⭐ start_all.ps1/.bat      # Run this to start (every time)
├── 🛑 stop_all.ps1            # Stop all services
├── 
├── 🔧 kaira_unified.py        # Backend server
├── 🎨 kaira_voice_simple.py   # Pygame voice UI
├── 📚 retrieval.py            # RAG system
├── 
├── 📖 SETUP_GUIDE.md          # Setup instructions
├── 🎮 GPU_OPTIMIZATION.md     # GPU configuration
├── 📄 README.md               # Main documentation
├── 
└── .env                       # Configuration (auto-created)
```

---

## **✅ Complete Workflow Summary**

### **First Time Setup:**
```powershell
# 1. Clone repo
git clone https://github.com/Aaryan-549/KAIRA.git
cd KAIRA

# 2. Run setup (downloads everything)
.\setup_complete.ps1
```

### **Every Time You Use KAIRA:**
```powershell
# Start everything
.\start_all.ps1

# Talk to KAIRA (press SPACE in Pygame window)
# ...

# Stop everything
.\stop_all.ps1
```

---

## **🎯 That's It!**

**Two commands to get started:**
1. `.\setup_complete.ps1` (one-time)
2. `.\start_all.ps1` (every time)

**Then press SPACE and talk to KAIRA!** 🤖

---

**Need help?** Check:
- [SETUP_GUIDE.md](SETUP_GUIDE.md) - Detailed setup
- [GPU_OPTIMIZATION.md](GPU_OPTIMIZATION.md) - GPU configuration
- [README.md](README.md) - Full documentation
