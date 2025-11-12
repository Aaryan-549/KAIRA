# KAIRA React Frontend - Quick Start Guide

## 🚀 Get Started in 3 Steps

### Step 1: Install Node.js (if not already installed)

1. Download Node.js from: https://nodejs.org/
2. Install the LTS version
3. Verify installation:
   ```bash
   node --version
   npm --version
   ```

### Step 2: Install React Dependencies

Open a command prompt in the KAIRA folder and run:

```bash
cd robo-face-component
npm install
cd ..
```

This will install all React dependencies (only needs to be done once).

### Step 3: Launch KAIRA

Simply double-click:

```
launch_react_kaira.bat
```

Or run from command prompt:

```bash
launch_react_kaira.bat
```

**That's it!** 🎉

The script will:
- Start all 7 required services in separate windows
- Launch the React frontend in your browser
- Automatically open http://localhost:5173

## 🎯 What You'll See

1. **7 Terminal Windows** will open:
   - Camera Server
   - Camera Receiver
   - Face Recognition
   - Live API
   - KAIRA Core (Headless)
   - WebSocket Bridge
   - React Frontend

2. **Browser Window** will open showing:
   - Animated robot face
   - Connection status (should show "● Connected")
   - Status indicator (IDLE/LISTENING/THINKING/SPEAKING)
   - Conversation text display

## 🗣️ Using KAIRA

1. **Wake Word**: Say "Hey KAIRA" to activate listening
2. **Speak**: Talk to KAIRA
3. **Watch**: See real-time transcription and AI responses
4. **Face Animation**: The robot face animates based on:
   - Status (idle, listening, thinking, speaking)
   - Audio amplitude (mouth movement)

## 🛑 Stopping KAIRA

**Option 1**: Double-click `cleanup.bat`

**Option 2**: Close all terminal windows manually

## ⚠️ Troubleshooting

### Browser doesn't open automatically
- Wait 10 seconds for React server to start
- Manually open: http://localhost:5173

### "Connection Status" shows Disconnected
- Wait a few seconds for all services to start
- Check that all 7 terminal windows are running
- Check for errors in the "WebSocket Bridge" window

### Port already in use errors
- Run `cleanup.bat` first
- Then run `launch_react_kaira.bat` again

### React dependencies error
- Make sure you ran `npm install` in the robo-face-component folder

## 📝 Environment Setup

Make sure you have a `.env` file in the KAIRA folder with:

```
GENAI_API_KEY=your_google_gemini_api_key
```

## 🔄 Switching Back to Pygame UI

To use the original pygame interface:

```bash
python main.py
```

## 📚 More Information

- Full documentation: `REACT_FRONTEND_README.md`
- Architecture details: `REACT_FRONTEND_README.md`
- Customization guide: `REACT_FRONTEND_README.md`

---

**Enjoy KAIRA with the new React Frontend!** 🤖✨
