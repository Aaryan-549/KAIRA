# KAIRA Conversation Mode - Setup Guide

## ✅ Fixes Applied

### 1. **Message Disappearing Issue** - FIXED
- Messages now stay visible in chat history
- No more disappearing answers after they're spoken
- Duplicate prevention added

### 2. **Double Message Display** - FIXED
- Improved logic to show current vs history messages
- Messages only appear once in the chat
- "..." placeholder excluded from display

### 3. **Multiple Acknowledgement Sounds** - FIXED
- Wake word sound now only plays when transitioning from `idle` → `listening`
- Won't play when auto-resuming listening in conversation mode
- Prevents annoying repeated beeps

## ⚠️ IMPORTANT: Auto-Listen Not Working?

**The auto-listen feature REQUIRES the LiveAPI server to be running!**

### Why Auto-Listen Isn't Working:

From your logs, I can see:
```
webrtc_client - ERROR - WebRTC connection failed: Cannot connect to host localhost:8081
```

This means **`liveapi.py` is NOT running**.

### How the Auto-Listen Flow Works:

```
1. User says "Hey Kaira" → Conversation starts
2. User speaks → STT processes
3. Prompt sent to AI via liveapi.py
4. AI responds via liveapi.py
5. When AI finishes speaking → Auto-start listening again ✅
6. Loop continues until timeout or "Stop Kaira"
```

**Without liveapi.py running:**
- Step 3 fails (no AI server to send prompts to)
- Step 4 never happens (no AI response)
- Step 5 never triggers (auto-listen requires AI finish event)

## 🚀 How to Start the Full System

### Option 1: Run All Services (Recommended)

1. **Terminal 1 - Start LiveAPI Server:**
   ```bash
   cd KAIRA
   python liveapi.py
   ```
   Should show:
   ```
   ✅ KAIRA Live API Server Ready!
   🌐 Listening for WebRTC signaling on port 8081
   ```

2. **Terminal 2 - Start Headless Core:**
   ```bash
   cd KAIRA
   python main_headless.py
   ```
   Should show:
   ```
   🚀 KAIRA Core is running
   💬 Conversation mode: Say 'hey kaira' to start...
   ```

3. **Terminal 3 - Start WebSocket Bridge:**
   ```bash
   cd KAIRA
   python websocket_bridge.py
   ```
   Should show:
   ```
   Starting WebSocket Bridge on 0.0.0.0:8082
   ```

4. **Terminal 4 - Start React Frontend:**
   ```bash
   cd KAIRA/robo-face-component
   npm run dev
   ```

### Option 2: Use Launch Script (if available)
```bash
cd KAIRA
./launch_react_kaira.bat   # Windows
# or
./launch_react_kaira.sh    # Linux/Mac
```

## ✅ Verifying Everything Works

Once all services are running, you should see:

1. **React UI**: http://localhost:5173
   - "● Connected" in top right (green)
   - "Say 'Hey Kaira' to start a conversation..." message

2. **Console Logs**:
   ```
   liveapi.py: "ICE connection state is completed"
   main_headless.py: "Publishing conversation_active: True"
   websocket_bridge.py: "New WebSocket client connected"
   ```

## 🎯 Testing Conversation Mode

1. Say **"Hey Kaira"**
   - Status should change to "LISTENING"
   - Wake word beep plays ONCE
   - "● ACTIVE" appears next to "Conversation"

2. Ask a question: **"Who are you?"**
   - Your question appears in blue bubble (left side)
   - Status changes to "THINKING"
   - Then "SPEAKING" when AI responds
   - AI response appears in green bubble (right side)

3. **Auto-Listen Triggers** (requires liveapi.py):
   - After AI finishes speaking
   - Status automatically returns to "LISTENING"
   - NO beep sound (to avoid annoyance)
   - You can immediately ask another question

4. Continue the conversation naturally

5. End conversation:
   - Say **"Stop Kaira"**, OR
   - Wait **10 seconds** in silence
   - "● ACTIVE" indicator disappears
   - History clears

## 🐛 Troubleshooting

### "WebRTC connection failed"
- ❌ **Cause**: `liveapi.py` not running on port 8081
- ✅ **Fix**: Start `liveapi.py` in a separate terminal

### "Auto-listen not triggering"
- ❌ **Cause**: No AI response received
- ✅ **Fix**: Make sure `liveapi.py` is running and connected

### "Double messages in chat"
- ❌ **Cause**: Old UI code (should be fixed now)
- ✅ **Fix**: Refresh the React page (Ctrl+R)

### "Wake word beep plays multiple times"
- ❌ **Cause**: Status flipping rapidly
- ✅ **Fix**: Now only plays on idle → listening transition

### "Messages disappear after speaking"
- ❌ **Cause**: History management issue (should be fixed now)
- ✅ **Fix**: Messages now persist in conversation history

## 📝 Summary of Changes

### Backend ([kaira_core.py](kaira_core.py))
- ✅ Conversation mode state tracking
- ✅ 10-second inactivity timeout
- ✅ Auto-listen after AI response
- ✅ Full conversation history sent to LLM

### Frontend ([App.jsx](robo-face-component/src/App.jsx))
- ✅ Chat bubble UI (blue=user, green=AI)
- ✅ Duplicate message prevention
- ✅ Wake word sound plays only once
- ✅ Auto-scroll to latest message
- ✅ "● ACTIVE" indicator

### State Monitor ([main_headless.py](main_headless.py))
- ✅ Publishes `is_final` flags
- ✅ Tracks conversation_active state

### AI Service ([liveapi.py](liveapi.py))
- ✅ Accepts conversation history
- ✅ Sends full context to Gemini

---

**Need help?** Check that all 4 services are running and ports 8081, 8082, 5173 are not blocked.
