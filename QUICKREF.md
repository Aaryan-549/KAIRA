# KAIRA v2.0 - Quick Reference Card

## 🚀 Quick Start (30 seconds)

```bash
# 1. Setup (first time only)
.\setup_optimized.ps1

# 2. Start service
python kaira_unified.py

# 3. Start face (new terminal)
python speaking_face_v2.py

# 4. Press SPACE and talk!
```

---

## ⌨️ Keyboard Controls

| Key | Action |
|-----|--------|
| `SPACE` | Start/Stop recording |
| `F` | Toggle fullscreen |
| `ESC` | Exit |

---

## 🔧 Configuration (Edit .env)

### Speed Config (Demo)
```
USE_LOCAL_LLM=false
GROQ_API_KEY=your_key
WHISPER_MODEL=base
```

### Privacy Config (Offline)
```
USE_LOCAL_LLM=true
WHISPER_MODEL=base
```

---

## 🌐 API Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/` | GET | Service info |
| `/health` | GET | Health check |
| `/talk` | POST | Voice → Voice |
| `/chat` | POST | Text → Text |
| `/talk_stream` | WS | Streaming voice |

---

## 📊 Performance

| Metric | Before | After |
|--------|--------|-------|
| Response | 10s | 2s |
| Services | 4 | 1 |
| Memory | 800MB | 400MB |

---

## 🐛 Quick Fixes

### Service won't start
```bash
pip install -r requirements_optimized.txt
```

### No API key
```bash
# Get Groq key (FREE): https://console.groq.com/keys
echo "GROQ_API_KEY=your_key" >> .env
```

### Port in use
```bash
# Change port in .env
SERVICE_PORT=8001
```

---

## 📁 Key Files

- `kaira_unified.py` - Main service
- `speaking_face_v2.py` - Client UI
- `.env` - Configuration
- `MIGRATION.md` - Full guide

---

## 🆘 Help

**Detailed Docs**: See MIGRATION.md
**Comparison**: See COMPARISON.md
**Examples**: See README_V2.md

---

**Made with ❤️ by Team KAIRA**
