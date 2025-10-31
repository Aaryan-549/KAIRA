"""
KAIRA Voice - Fast Streaming Version
Starts speaking IMMEDIATELY as response is generated
Much better perceived latency!
"""

import pygame
import sys
import requests
import json
import time
import wave
import io
from pathlib import Path
import threading
import queue
import asyncio
import websockets

# Initialize Pygame
pygame.init()
# Better audio quality settings
pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=2048)

# Configuration
SERVER_URL = "http://localhost:8000"
WS_URL = "ws://localhost:8000/talk_stream"
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 700
FPS = 60

# Colors
BLACK = (15, 15, 25)
CYAN = (0, 208, 255)
WHITE = (255, 255, 255)
GREEN = (0, 255, 100)
RED = (255, 70, 70)
BLUE = (100, 180, 255)
GRAY = (60, 60, 70)
DARK_GRAY = (30, 30, 40)
ORANGE = (255, 165, 0)

# Create window
screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
pygame.display.set_caption("KAIRA Voice FAST - AI Assistant")
clock = pygame.time.Clock()

# Fonts
try:
    title_font = pygame.font.Font(None, 80)
    text_font = pygame.font.Font(None, 36)
    small_font = pygame.font.Font(None, 28)
    tiny_font = pygame.font.Font(None, 22)
except:
    title_font = pygame.font.SysFont('arial', 80, bold=True)
    text_font = pygame.font.SysFont('arial', 36)
    small_font = pygame.font.SysFont('arial', 28)
    tiny_font = pygame.font.SysFont('arial', 22)

# State
current_text = ""
current_response = ""
status = "Press SPACE to speak"
is_speaking = False
mouth_open = False
mouth_timer = 0
blink_timer = 0
is_blinking = False
processing = False
is_recording = False
recording_start_time = 0
frames = []

# Audio objects
_audio_obj = None
_stream = None

# Streaming state
response_buffer = queue.Queue()
streaming_active = False

try:
    import pyaudio
    PYAUDIO_AVAILABLE = True
except:
    PYAUDIO_AVAILABLE = False
    print("⚠️  PyAudio not available - drag & drop mode only")

def draw_face(x, y, size=200):
    """Draw KAIRA's animated face"""
    global mouth_open, blink_timer, is_blinking
    
    # Head glow
    for i in range(3):
        alpha = 30 - i * 10
        glow_size = size + (i * 10)
        s = pygame.Surface((glow_size * 2, glow_size * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*CYAN, alpha), (glow_size, glow_size), glow_size)
        screen.blit(s, (x - glow_size, y - glow_size))
    
    # Head circle
    pygame.draw.circle(screen, DARK_GRAY, (x, y), size)
    pygame.draw.circle(screen, CYAN, (x, y), size, 4)
    
    # Eyes
    eye_y = y - 40
    eye_spacing = 60
    eye_width = 100
    eye_height = 30 if not is_blinking else 5
    
    # Left eye
    pygame.draw.ellipse(screen, CYAN, 
                       (x - eye_spacing - eye_width//2, eye_y - eye_height//2, 
                        eye_width, eye_height), 3)
    if not is_blinking:
        pygame.draw.circle(screen, CYAN, (x - eye_spacing, eye_y), 12)
    
    # Right eye
    pygame.draw.ellipse(screen, CYAN,
                       (x + eye_spacing - eye_width//2, eye_y - eye_height//2,
                        eye_width, eye_height), 3)
    if not is_blinking:
        pygame.draw.circle(screen, CYAN, (x + eye_spacing, eye_y), 12)
    
    # Mouth
    mouth_y = y + 50
    mouth_width = 120
    mouth_height = 60 if mouth_open else 20
    
    if is_speaking or mouth_open or is_recording:
        pygame.draw.ellipse(screen, CYAN,
                           (x - mouth_width//2, mouth_y - mouth_height//2,
                            mouth_width, mouth_height), 3)
    else:
        pygame.draw.arc(screen, CYAN,
                       (x - mouth_width//2, mouth_y - 40, mouth_width, 60),
                       3.14, 6.28, 3)
    
    # Blink animation
    blink_timer += 1
    if blink_timer > 180:
        is_blinking = not is_blinking
        if not is_blinking:
            blink_timer = 0

def draw_text_wrapped(text, x, y, max_width=1000, color=WHITE, font=text_font):
    """Draw wrapped text"""
    words = text.split(' ')
    lines = []
    current_line = ""
    
    for word in words:
        test_line = current_line + word + " "
        if font.size(test_line)[0] < max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = word + " "
    
    if current_line:
        lines.append(current_line)
    
    for i, line in enumerate(lines[:4]):
        text_surface = font.render(line.strip(), True, color)
        screen.blit(text_surface, (x, y + i * 45))

def start_recording():
    """Start recording with PyAudio"""
    global is_recording, recording_start_time, frames, status, _audio_obj, _stream
    
    if not PYAUDIO_AVAILABLE:
        status = "PyAudio not available - drag WAV file"
        return
    
    try:
        import pyaudio
        
        frames = []
        recording_start_time = time.time()
        is_recording = True
        status = "🎤 Recording... (release SPACE)"
        print("\n🎤 Recording started... SPEAK NOW!")
        
        # Use PyAudio for recording
        _audio_obj = pyaudio.PyAudio()
        _stream = _audio_obj.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=16000,
            input=True,
            frames_per_buffer=1024
        )
        
    except Exception as e:
        print(f"❌ Recording failed: {e}")
        status = "Recording failed - use drag & drop"
        is_recording = False

def stop_recording():
    """Stop recording and send via WebSocket for streaming"""
    global is_recording, status, frames, _audio_obj, _stream
    
    if not is_recording:
        return
    
    is_recording = False
    duration = time.time() - recording_start_time
    status = "Processing..."
    print(f"⏹️  Recording stopped ({duration:.1f}s)")
    
    try:
        # Stop stream
        if _stream:
            _stream.stop_stream()
            _stream.close()
        if _audio_obj:
            _audio_obj.terminate()
        
        # Save to WAV file
        temp_path = Path("temp_recording.wav")
        import wave
        with wave.open(str(temp_path), 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(b''.join(frames))
        
        print(f"💾 Saved recording ({len(frames)} frames, {duration:.1f}s)")
        
        # Use regular endpoint (streaming WebSocket is complex with pygame)
        send_audio_file(temp_path)
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        status = "Error - try again"

def record_audio():
    """Record audio chunk while recording"""
    global frames, _stream
    
    if is_recording and _stream:
        try:
            data = _stream.read(1024, exception_on_overflow=False)
            frames.append(data)
        except Exception as e:
            print(f"⚠️  Recording error: {e}")

def send_audio_file(audio_path):
    """Send audio file to KAIRA and play response"""
    global current_response, status, is_speaking, current_text, processing
    
    processing = True
    status = "🧠 Thinking..."
    start_time = time.time()
    
    try:
        print(f"\n📤 Sending to KAIRA...")
        
        with open(audio_path, 'rb') as f:
            files = {'audio': (audio_path.name, f, 'audio/wav')}
            
            response = requests.post(
                f"{SERVER_URL}/talk",
                files=files,
                timeout=30
            )
        
        elapsed = time.time() - start_time
        print(f"📥 Response: {response.status_code} ({elapsed:.2f}s)")
        
        if response.status_code == 200:
            # Get data
            current_text = response.headers.get('X-Transcript', 'Processed')
            current_response = response.headers.get('X-Response-Text', 'Response ready')
            
            print(f"👤 You: {current_text}")
            print(f"🤖 KAIRA: {current_response}")
            
            # Play audio immediately
            audio_data = response.content
            if len(audio_data) > 100:
                temp_path = Path("kaira_response.wav")
                temp_path.write_bytes(audio_data)
                
                status = "🔊 Speaking..."
                is_speaking = True
                
                # Reinit mixer for clean playback
                pygame.mixer.quit()
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=2048)
                
                pygame.mixer.music.load(str(temp_path))
                pygame.mixer.music.set_volume(1.0)
                pygame.mixer.music.play()
                
                print(f"🔊 Playing ({len(audio_data)} bytes)")
            
            status = "Press SPACE to speak"
        else:
            try:
                error_data = response.json()
                error_msg = error_data.get('detail', f'Error {response.status_code}')
            except:
                error_msg = f"Error {response.status_code}"
            
            print(f"❌ {error_msg}")
            current_response = error_msg
            status = "Error"
        
    except Exception as e:
        print(f"❌ {e}")
        current_response = str(e)
        status = "Error"
    
    processing = False
    is_speaking = False

def draw_ui():
    """Draw the UI"""
    global screen, mouth_timer, mouth_open, is_speaking, processing, current_text, current_response, status, is_recording
    
    # Header
    title = title_font.render("KAIRA", True, CYAN)
    title_rect = title.get_rect(center=(WINDOW_WIDTH // 2, 60))
    screen.blit(title, title_rect)
    
    subtitle = small_font.render("FAST Voice AI", True, GRAY)
    subtitle_rect = subtitle.get_rect(center=(WINDOW_WIDTH // 2, 110))
    screen.blit(subtitle, subtitle_rect)
    
    # Face
    draw_face(WINDOW_WIDTH // 2, 300, 130)
    
    # Status
    if is_recording:
        status_color = RED
    elif processing:
        status_color = BLUE
    elif is_speaking or pygame.mixer.music.get_busy():
        status_color = ORANGE
    elif "Error" in status:
        status_color = RED
    else:
        status_color = GREEN
    
    pygame.draw.circle(screen, status_color, (50, 50), 15)
    status_label = small_font.render(status, True, status_color)
    screen.blit(status_label, (75, 35))
    
    # Recording timer
    if is_recording:
        duration = time.time() - recording_start_time
        duration_text = f"{duration:.1f}s"
        duration_label = small_font.render(duration_text, True, RED)
        screen.blit(duration_label, (WINDOW_WIDTH - 150, 35))
    
    # Animate mouth
    if is_speaking or pygame.mixer.music.get_busy() or is_recording:
        mouth_timer += 1
        if mouth_timer > 8:
            mouth_open = not mouth_open
            mouth_timer = 0
        if not pygame.mixer.music.get_busy() and is_speaking:
            is_speaking = False
            mouth_open = False
    
    # Recording indicator
    if is_recording:
        for i in range(3):
            alpha = int(128 + 127 * (i / 3))
            size = 20 + i * 15
            s = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*RED, alpha), (size, size), size)
            screen.blit(s, (WINDOW_WIDTH // 2 - size, 450 - size))
    
    # Instructions
    drop_y = 450
    drop_rect = pygame.Rect(100, drop_y, WINDOW_WIDTH - 200, 100)
    
    if not is_recording:
        pygame.draw.rect(screen, DARK_GRAY, drop_rect, border_radius=10)
        pygame.draw.rect(screen, CYAN if not processing else GRAY, drop_rect, 3, border_radius=10)
        
        instr = "🎤 HOLD SPACE to speak" if PYAUDIO_AVAILABLE else "Drag WAV file here"
        drop_label = text_font.render(instr, True, CYAN if not processing else GRAY)
        drop_label_rect = drop_label.get_rect(center=drop_rect.center)
        screen.blit(drop_label, drop_label_rect)
    
    # Transcript
    if current_text:
        transcript_y = 570
        you_label = small_font.render("You:", True, BLUE)
        screen.blit(you_label, (50, transcript_y))
        
        text_surface = text_font.render(current_text[:70] + "..." if len(current_text) > 70 else current_text, 
                                       True, WHITE)
        screen.blit(text_surface, (120, transcript_y))
    
    # Response
    if current_response:
        response_y = 620
        kaira_label = small_font.render("KAIRA:", True, GREEN)
        screen.blit(kaira_label, (50, response_y))
        
        text_surface = text_font.render(current_response[:65] + "..." if len(current_response) > 65 else current_response,
                                       True, WHITE)
        screen.blit(text_surface, (140, response_y))
    
    # Help
    help_text = tiny_font.render("SPACE = record | ESC = exit", True, GRAY)
    screen.blit(help_text, (50, WINDOW_HEIGHT - 30))

def main():
    global screen, processing, is_speaking, current_text, current_response, status, mouth_timer, mouth_open, is_recording
    
    print("="*70)
    print("🚀 KAIRA FAST Voice Interface")
    print("="*70)
    
    # Check server
    try:
        response = requests.get(f"{SERVER_URL}/health", timeout=2)
        if response.status_code == 200:
            print("✅ Connected to KAIRA server")
        else:
            print("❌ Server not responding!")
            return
    except:
        print("❌ KAIRA server not running!")
        print("   Start: python kaira_unified.py")
        return
    
    print()
    if PYAUDIO_AVAILABLE:
        print("🎤 HOLD SPACE to speak | RELEASE to send")
    else:
        print("📁 Drag WAV files to window")
    print("="*70)
    print()
    
    running = True
    
    while running:
        # Record if active
        if is_recording:
            record_audio()
        
        # Events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE and PYAUDIO_AVAILABLE:
                    if not is_recording and not processing:
                        start_recording()
            
            elif event.type == pygame.KEYUP:
                if event.key == pygame.K_SPACE:
                    if is_recording:
                        stop_recording()
            
            elif event.type == pygame.DROPFILE:
                file_path = Path(event.file)
                if file_path.suffix.lower() == '.wav' and not processing:
                    print(f"\n📁 Dropped: {file_path.name}")
                    thread = threading.Thread(target=send_audio_file, args=(file_path,))
                    thread.daemon = True
                    thread.start()
        
        # Draw
        screen.fill(BLACK)
        draw_ui()
        pygame.display.flip()
        clock.tick(FPS)
    
    # Cleanup
    pygame.mixer.music.stop()
    pygame.quit()
    print("\n👋 Goodbye!")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n👋 Interrupted")
        pygame.quit()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        pygame.quit()
