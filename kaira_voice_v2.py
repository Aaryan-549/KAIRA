"""
KAIRA Voice Interface v2
Uses pygame.mixer for audio - no PyAudio needed!
Better quality, no hanging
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

# Initialize Pygame
pygame.init()
# Better audio quality settings - match Piper's output exactly
pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=2048)

# Configuration
SERVER_URL = "http://localhost:8000"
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
pygame.display.set_caption("KAIRA Voice v2.0 - AI Assistant")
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
    
    if is_speaking or mouth_open:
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
    """Start recording with pygame.mixer"""
    global is_recording, recording_start_time, frames, status
    
    try:
        import pyaudio
        import wave
        
        frames = []
        recording_start_time = time.time()
        is_recording = True
        status = "🎤 Recording... (release SPACE)"
        print("\n🎤 Recording started... SPEAK NOW!")
        
        # Use PyAudio for recording
        audio = pyaudio.PyAudio()
        stream = audio.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=16000,
            input=True,
            frames_per_buffer=1024
        )
        
        # Store for later use
        global _audio_obj, _stream
        _audio_obj = audio
        _stream = stream
        
    except Exception as e:
        print(f"❌ Recording failed: {e}")
        status = "Recording failed - use drag & drop instead"
        is_recording = False

def stop_recording():
    """Stop recording and send to KAIRA"""
    global is_recording, status, frames, _audio_obj, _stream
    
    if not is_recording:
        return
    
    is_recording = False
    duration = time.time() - recording_start_time
    status = "Processing..."
    print(f"⏹️  Recording stopped ({duration:.1f}s)")
    
    try:
        # Stop stream
        _stream.stop_stream()
        _stream.close()
        _audio_obj.terminate()
        
        # Save to WAV file
        temp_path = Path("temp_recording.wav")
        with wave.open(str(temp_path), 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(b''.join(frames))
        
        print(f"💾 Saved recording ({len(frames)} frames, {duration:.1f}s)")
        
        # Send to KAIRA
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

# Audio objects
_audio_obj = None
_stream = None

def send_audio_file(audio_path):
    """Send audio file to KAIRA and play response"""
    global current_response, status, is_speaking, current_text, processing
    
    processing = True
    status = "🧠 Processing your question..."
    start_time = time.time()
    
    try:
        print(f"\n📤 Sending {audio_path} to KAIRA...")
        
        with open(audio_path, 'rb') as f:
            files = {'audio': (audio_path.name, f, 'audio/wav')}
            
            response = requests.post(
                f"{SERVER_URL}/talk",
                files=files,
                timeout=30
            )
        
        elapsed = time.time() - start_time
        print(f"📥 Response: {response.status_code} (took {elapsed:.2f}s)")
        
        if response.status_code == 200:
            # Get transcript and response from headers
            current_text = response.headers.get('X-Transcript', 'Processed')
            current_response = response.headers.get('X-Response-Text', 'Response ready')
            processing_time = response.headers.get('X-Processing-Time', 'N/A')
            
            print(f"👤 You: {current_text}")
            print(f"🤖 KAIRA: {current_response}")
            print(f"⚡ Server processing time: {processing_time}s")
            print(f"⚡ Total round-trip: {elapsed:.2f}s")
            
            # Save and play audio
            audio_data = response.content
            if len(audio_data) > 100:
                temp_path = Path("kaira_response.wav")
                temp_path.write_bytes(audio_data)
                
                status = "🔊 KAIRA speaking..."
                is_speaking = True
                
                # Re-initialize mixer to ensure clean playback
                pygame.mixer.quit()
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=2048)
                
                # Play using pygame mixer
                pygame.mixer.music.load(str(temp_path))
                pygame.mixer.music.set_volume(1.0)  # Max volume
                pygame.mixer.music.play()
                
                print("🔊 Playing response...")
                print(f"   Audio size: {len(audio_data)} bytes")
            else:
                print("⚠️  No audio in response")
            
            status = "Press SPACE to speak"
        else:
            try:
                error_data = response.json()
                error_msg = error_data.get('detail', f'Error {response.status_code}')
            except:
                error_msg = f"Error {response.status_code}"
            
            print(f"❌ {error_msg}")
            current_response = error_msg
            status = "Error - try again"
        
    except Exception as e:
        error_msg = f"Error: {str(e)}"
        print(f"❌ {error_msg}")
        current_response = error_msg
        status = "Error - try again"
    
    processing = False
    is_speaking = False

def draw_ui():
    """Draw the UI"""
    global screen, mouth_timer, mouth_open, is_speaking, processing, current_text, current_response, status, is_recording
    
    # Header
    title = title_font.render("KAIRA", True, CYAN)
    title_rect = title.get_rect(center=(WINDOW_WIDTH // 2, 60))
    screen.blit(title, title_rect)
    
    subtitle = small_font.render("Voice AI Assistant v2", True, GRAY)
    subtitle_rect = subtitle.get_rect(center=(WINDOW_WIDTH // 2, 110))
    screen.blit(subtitle, subtitle_rect)
    
    # Face
    draw_face(WINDOW_WIDTH // 2, 300, 130)
    
    # Status indicator
    if is_recording:
        status_color = RED
    elif processing:
        status_color = BLUE
    elif is_speaking:
        status_color = ORANGE
    elif "Error" in status:
        status_color = RED
    else:
        status_color = GREEN
    
    pygame.draw.circle(screen, status_color, (50, 50), 15)
    status_label = small_font.render(status, True, status_color)
    screen.blit(status_label, (75, 35))
    
    # Recording duration
    if is_recording:
        duration = time.time() - recording_start_time
        duration_text = f"Recording: {duration:.1f}s"
        duration_label = small_font.render(duration_text, True, RED)
        screen.blit(duration_label, (WINDOW_WIDTH - 250, 35))
    
    # Animate mouth when speaking
    if is_speaking or pygame.mixer.music.get_busy() or is_recording:
        mouth_timer += 1
        if mouth_timer > 8:
            mouth_open = not mouth_open
            mouth_timer = 0
        if not pygame.mixer.music.get_busy() and is_speaking:
            is_speaking = False
            mouth_open = False
    
    # Voice indicator  
    if is_recording:
        # Animated recording indicator
        for i in range(3):
            alpha = int(128 + 127 * (i / 3))
            size = 20 + i * 15
            s = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*RED, alpha), (size, size), size)
            screen.blit(s, (WINDOW_WIDTH // 2 - size, 450 - size))
    
    # Instructions area
    drop_y = 450
    drop_rect = pygame.Rect(100, drop_y, WINDOW_WIDTH - 200, 100)
    
    if not is_recording:
        pygame.draw.rect(screen, DARK_GRAY, drop_rect, border_radius=10)
        pygame.draw.rect(screen, CYAN if not processing else GRAY, drop_rect, 3, border_radius=10)
        
        drop_text = "🎤 HOLD SPACE to record | Or drag WAV file"
        drop_label = text_font.render(drop_text, True, CYAN if not processing else GRAY)
        drop_label_rect = drop_label.get_rect(center=drop_rect.center)
        screen.blit(drop_label, drop_label_rect)
    
    # Transcript
    if current_text:
        transcript_y = 570
        you_label = small_font.render("You said:", True, BLUE)
        screen.blit(you_label, (50, transcript_y))
        
        text_surface = text_font.render(current_text[:80] + "..." if len(current_text) > 80 else current_text, 
                                       True, WHITE)
        screen.blit(text_surface, (50, transcript_y + 35))
    
    # Response
    if current_response:
        response_y = 620
        kaira_label = small_font.render("KAIRA:", True, GREEN)
        screen.blit(kaira_label, (50, response_y))
        
        text_surface = text_font.render(current_response[:80] + "..." if len(current_response) > 80 else current_response,
                                       True, WHITE)
        screen.blit(text_surface, (50, response_y + 35))
    
    # Instructions
    instructions = "HOLD SPACE to record (1-2 sec) | RELEASE to send | Drag WAV file | ESC to exit"
    help_text = tiny_font.render(instructions, True, GRAY)
    screen.blit(help_text, (50, WINDOW_HEIGHT - 30))

def open_voice_recorder():
    """Open Windows Voice Recorder"""
    import subprocess
    try:
        subprocess.Popen(['start', 'ms-sound-recorder:'], shell=True)
        print("🎤 Opened Windows Voice Recorder")
        print("   Record your question, save it, then drag the WAV file to KAIRA")
    except Exception as e:
        print(f"⚠️  Could not open recorder: {e}")

def main():
    global screen, processing, is_speaking, current_text, current_response, status, mouth_timer, mouth_open, is_recording
    
    print("="*70)
    print("🤖 KAIRA Voice Interface v2.0")
    print("="*70)
    
    # Check server
    try:
        response = requests.get(f"{SERVER_URL}/health", timeout=2)
        if response.status_code == 200:
            print("✅ Connected to KAIRA server")
        else:
            print("❌ KAIRA server not responding!")
            return
    except:
        print("❌ KAIRA server not running!")
        print("   Start it first: python kaira_unified.py")
        return
    
    print()
    print("🎤 Voice Mode Active")
    print()
    print("Method 1: Press SPACE to record")
    print("  1. HOLD SPACE and speak clearly")
    print("  2. RELEASE SPACE to send")
    print()
    print("Method 2: Drag WAV file")
    print("  - Drag & drop any .wav file into the window")
    print()
    print("ESC - Exit")
    print("="*70)
    print()
    
    running = True
    
    while running:
        # Record audio if recording
        if is_recording:
            record_audio()
        
        # Handle events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                
                elif event.key == pygame.K_SPACE:
                    if not is_recording and not processing:
                        start_recording()
            
            elif event.type == pygame.KEYUP:
                if event.key == pygame.K_SPACE:
                    if is_recording:
                        stop_recording()
            
            elif event.type == pygame.DROPFILE:
                # File dropped
                dropped_file = event.file
                file_path = Path(dropped_file)
                
                if file_path.suffix.lower() == '.wav' and not processing:
                    print(f"\n📁 File dropped: {file_path.name}")
                    # Process in thread to not block UI
                    thread = threading.Thread(target=send_audio_file, args=(file_path,))
                    thread.daemon = True
                    thread.start()
                elif file_path.suffix.lower() != '.wav':
                    print(f"⚠️  Please drop a WAV file (got {file_path.suffix})")
                    status = "⚠️  Only WAV files accepted"
        
        # Draw everything
        screen.fill(BLACK)
        draw_ui()
        
        # Update display
        pygame.display.flip()
        clock.tick(FPS)
    
    # Cleanup
    pygame.mixer.music.stop()
    pygame.quit()
    print("\n👋 KAIRA Voice closed. Goodbye!")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Interrupted by user")
        pygame.quit()
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        pygame.quit()
