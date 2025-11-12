# KAIRA React Frontend Integration

This document explains how to run KAIRA with the new React frontend instead of the pygame UI.

## Overview

The KAIRA system has been updated to support a modern React-based web frontend that replaces the pygame UI. The new architecture includes:

- **React Frontend**: Modern web UI with animated robot face
- **WebSocket Bridge**: Real-time communication between backend and frontend
- **Headless Backend**: Runs without pygame, publishes state via ZMQ

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   React Frontend                        │
│              (http://localhost:5173)                    │
│  - Animated robot face with expressions                │
│  - Real-time audio visualization                       │
│  - Text display for conversations                      │
└───────────────────────┬─────────────────────────────────┘
                        │ WebSocket
                        │
┌───────────────────────▼─────────────────────────────────┐
│              WebSocket Bridge (Port 8082)               │
│  - Connects React to ZMQ backend                        │
│  - Real-time state synchronization                      │
└───────────────────────┬─────────────────────────────────┘
                        │ ZMQ (Ports 5556, 5558, 5559)
                        │
┌───────────────────────▼─────────────────────────────────┐
│                 KAIRA Backend Services                  │
│  - Camera Server (Port 8080)                            │
│  - Camera Receiver                                      │
│  - Face Recognition                                     │
│  - Live API (Port 8081)                                 │
│  - KAIRA Core (Headless Mode)                           │
└─────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites

1. **Python Dependencies**: Already installed from `requirements.txt`
2. **Node.js & npm**: Required for React app
   - Download from: https://nodejs.org/
   - Verify installation: `node --version` and `npm --version`

### Installation

1. **Install React Dependencies**:
   ```bash
   cd robo-face-component
   npm install
   cd ..
   ```

### Running KAIRA with React Frontend

**Option 1: Using the Launch Script (Recommended)**

Simply double-click or run:
```bash
launch_react_kaira.bat
```

This will automatically:
- Start all 7 required services in separate windows
- Open the React frontend in your browser
- Connect everything together

**Option 2: Manual Launch**

Open 7 separate command prompts and run:

```bash
# Terminal 1: Camera Server
python serve_camera.py

# Terminal 2: Camera Receiver
python camera_recv.py

# Terminal 3: Face Recognition
python face_recognition_service.py

# Terminal 4: Live API
python liveapi.py

# Terminal 5: KAIRA Core (Headless)
python main_headless.py

# Terminal 6: WebSocket Bridge
python websocket_bridge.py

# Terminal 7: React Frontend
cd robo-face-component
npm run dev
```

Then open your browser to: http://localhost:5173

## Stopping Services

**Option 1: Using Cleanup Script**
```bash
cleanup.bat
```

**Option 2: Manual**
- Close each terminal window
- Or press Ctrl+C in each terminal

## Features

### React Frontend Features

1. **Animated Robot Face**
   - Smooth expression transitions (neutral, happy, sad, surprised, angry)
   - Real-time mouth movement based on audio amplitude
   - Subtle eye pupil movement for lifelike appearance

2. **Real-Time Display**
   - Connection status indicator
   - Current status (idle, listening, thinking, speaking)
   - User speech transcription
   - KAIRA AI responses

3. **Visual Feedback**
   - Color-coded status indicators
   - Pulsing animations during different states
   - Smooth transitions and animations

### New Backend Components

1. **main_headless.py**
   - Runs KAIRA core without pygame UI
   - Publishes state updates via ZMQ (port 5559)
   - Monitors and broadcasts:
     - User transcriptions
     - AI responses
     - Audio amplitude
     - System status

2. **websocket_bridge.py**
   - WebSocket server on port 8082
   - Subscribes to ZMQ topics (5556, 5558, 5559)
   - Forwards real-time data to React frontend
   - Manages multiple WebSocket clients

## Ports Used

| Service | Port | Protocol | Purpose |
|---------|------|----------|---------|
| Camera Server | 8080 | HTTP/WebRTC | Webcam streaming |
| Live API | 8081 | HTTP/WebRTC | Gemini AI + Audio |
| WebSocket Bridge | 8082 | WebSocket | React ↔ Backend |
| React Dev Server | 5173 | HTTP | Frontend UI |
| ZMQ UI State | 5559 | ZMQ PUB/SUB | Backend → Bridge |
| ZMQ AI Responses | 5556 | ZMQ PUB/SUB | AI → Backend |
| ZMQ Face Recognition | 5558 | ZMQ PUB/SUB | Face → AI |

## Comparison: Pygame vs React

| Feature | Pygame UI | React UI |
|---------|-----------|----------|
| Interface | Desktop window | Web browser |
| Animation | Custom sprites | SVG + CSS animations |
| Deployment | Local only | Can be deployed to web |
| Customization | Moderate | Easy (HTML/CSS/JS) |
| Accessibility | Limited | Full web accessibility |
| Remote Access | No | Yes (with proper setup) |
| Development | Python | JavaScript/React |

## Development

### Modifying the React Frontend

1. **Edit Components**:
   - `robo-face-component/src/App.jsx` - Main app logic
   - `robo-face-component/src/Face.jsx` - Robot face component
   - `robo-face-component/src/App.css` - Styling

2. **Hot Reload**: Changes are automatically reflected in the browser

3. **Build for Production**:
   ```bash
   cd robo-face-component
   npm run build
   ```

### Modifying Backend State Publishing

Edit `main_headless.py` to change what state is published:

```python
def publish_state(self, msg_type, data):
    """Publish state updates to React frontend"""
    message = {
        'type': msg_type,
        **data
    }
    self.ui_publisher.send_json(message)
```

### Adding New WebSocket Messages

Edit `websocket_bridge.py` to handle new message types:

```python
async def zmq_ui_state_listener(self):
    # Add new message type handling here
    if msg_type == 'your_new_type':
        # Process and broadcast
        pass
```

## Troubleshooting

### React Frontend Not Connecting

1. Check WebSocket Bridge is running (port 8082)
2. Check browser console for errors (F12)
3. Verify all backend services are running

### No Audio Visualization

1. Ensure main_headless.py is publishing audio amplitude
2. Check WebSocket connection in browser console
3. Verify audio input is working

### Services Not Starting

1. Check if ports are already in use:
   ```bash
   netstat -an | findstr "8080 8081 8082 5173"
   ```
2. Run cleanup.bat to kill existing processes
3. Check Python dependencies are installed

### Browser Not Opening Automatically

1. Wait a few more seconds for React server to start
2. Manually navigate to: http://localhost:5173
3. Check if port 5173 is available

## Running Original Pygame UI

To run the original pygame frontend:

```bash
python main.py
```

This will start KAIRA with the original pygame interface.

## Environment Variables

Create a `.env` file with:

```
GENAI_API_KEY=your_google_gemini_api_key
```

## Next Steps

1. **Customize the UI**: Modify `App.css` to change colors and styling
2. **Add Features**: Extend `App.jsx` to add new functionality
3. **Deploy**: Build the React app and deploy to a web server
4. **Mobile**: The React UI is responsive and works on mobile browsers

## Support

For issues or questions:
- Check the main README.md
- Review the console logs in both terminal and browser
- Ensure all services are running

---

**Enjoy your new KAIRA React Frontend!** 🤖✨
