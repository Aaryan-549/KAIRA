"""
KAIRA Voice Interface
Press SPACE to record, release to send
KAIRA responds with voice
"""

import pygame
import sys
import requests
import json
import time
import io
import wave
from pathlib import Path

# Try to import audio
try:
    import pyaudio
    AUDIO_AVAILABLE = True
except:
    AUDIO_AVAILABLE = False
    print("❌ PyAudio not available!")
    sys.exit(1)

# Initialize Pygame
pygame.init()

# Configuration
SERVER_URL = "http://localhost:8000"
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 700
FPS = 60

# Audio settings
CHUNK = 1024
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000

# Colors
BLACK = (15, 15, 25)
CYAN = (0, 208, 255)
WHITE = (255, 255, 255)
GREEN = (0, 255, 100)
RED = (255, 70, 70)
BLUE = (100, 180, 255)
GRAY = (60, 60, 70)
DARK_GRAY = (30, 30, 40)

# Create window
screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
pygame.display.set_caption("KAIRA Voice - AI Assistant")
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
is_recording = False
is_speaking = False
mouth_open = False
mouth_timer = 0
blink_timer = 0
is_blinking = False
recording_start_time = 0
recording_duration = 0

# Audio objects
audio = None
stream = None
frames = []

def init_audio():
    """Initialize PyAudio with error handling"""
    global audio
    try:
        audio = pyaudio.PyAudio()
        
        # List available input devices
        print("\n🎤 Available microphones:")
        default_input = audio.get_default_input_device_info()
        print(f"   Default: {default_input['name']}")
        
        return True
    except Exception as e:
        print(f"❌ Audio initialization failed: {e}")
        return False

def start_recording():
    """Start recording audio"""
    global stream, frames, is_recording, status, recording_start_time, recording_duration
    
    try:
        frames = []
        recording_start_time = time.time()
        recording_duration = 0
        stream = audio.open(
            format=FORMAT,
            channels=CHANNELS,
            rate=RATE,
            input=True,
            frames_per_buffer=CHUNK,
            input_device_index=None  # Use default
        )
        is_recording = True
        status = "🎤 Recording... (release SPACE)"
        print("\n🎤 Recording started... SPEAK NOW!")
    except Exception as e:
        print(f"❌ Failed to start recording: {e}")
        status = f"Error: {str(e)}"
        is_recording = False

def stop_recording():
    """Stop recording and send to KAIRA"""
    global stream, is_recording, status, current_text, recording_duration
    
    if not is_recording:
        return
    
    is_recording = False
    recording_duration = time.time() - recording_start_time
    status = "Processing..."
    print(f"⏹️  Recording stopped ({recording_duration:.1f}s)")
    
    # Warn if too short
    if recording_duration < 0.5:
        print("⚠️  Recording very short - speak longer!")
        status = "Too short - try again"
        stream.stop_stream()
        stream.close()
        return
    
    try:
        # Stop and close stream
        stream.stop_stream()
        stream.close()
        
        # Save to WAV file in memory
        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, 'wb') as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(audio.get_sample_size(FORMAT))
            wf.setframerate(RATE)
            wf.writeframes(b''.join(frames))
        
        # Also save to file for debugging
        debug_file = Path("debug_recording.wav")
        debug_file.write_bytes(wav_buffer.getvalue())
        print(f"💾 Saved to {debug_file} ({len(frames)} frames, {recording_duration:.1f}s)")
        
        wav_buffer.seek(0)
        
        # Send to KAIRA
        send_audio_to_kaira(wav_buffer)
        
    except Exception as e:
        print(f"❌ Error processing recording: {e}")
        import traceback
        traceback.print_exc()
        status = f"Error: {str(e)}"

def send_audio_to_kaira(audio_file):
    """Send audio to KAIRA and get voice response"""
    global current_response, status, is_speaking, current_text
    
    status = "🧠 Thinking..."
    
    try:
        # Send audio to /talk endpoint
        files = {'audio': ('recording.wav', audio_file, 'audio/wav')}
        
        print("📤 Sending audio to KAIRA...")
        response = requests.post(
            f"{SERVER_URL}/talk",
            files=files,
            timeout=30
        )
        
        print(f"📥 Response status: {response.status_code}")
        
        if response.status_code == 200:
            # Check content type
            content_type = response.headers.get('content-type', '')
            print(f"📄 Content type: {content_type}")
            
            # If JSON response (error case), show it
            if 'json' in content_type:
                data = response.json()
                print(f"📋 JSON response: {data}")
                current_text = data.get('transcript', 'No transcript')
                current_response = data.get('response', 'No response')
                status = "Error - check console"
                return
            
            # Save and play audio response
            audio_data = response.content
            
            # Try to extract text from headers if available
            current_text = response.headers.get('X-Transcript', 'Listening...')
            current_response = response.headers.get('X-Response-Text', 'Speaking...')
            
            print(f"👤 You said: {current_text}")
            print(f"🤖 KAIRA: {current_response}")
            print(f"🔊 Audio size: {len(audio_data)} bytes")
            
            # Play audio response
            if len(audio_data) > 100:  # Valid audio file
                play_audio_response(audio_data)
            else:
                print("⚠️  No audio data received")
                status = "No audio response"
            
            status = "Press SPACE to speak"
        else:
            # Try to get error details
            try:
                error_data = response.json()
                error_msg = error_data.get('detail', f'Server error: {response.status_code}')
            except:
                error_msg = f"Server error: {response.status_code}"
            
            print(f"❌ {error_msg}")
            print(f"📋 Response text: {response.text[:200]}")
            current_response = error_msg
            status = "Error - Try again"
        
    except Exception as e:
        error_msg = f"Error: {str(e)}"
        print(f"❌ {error_msg}")
        import traceback
        traceback.print_exc()
        current_response = error_msg
        status = "Error - Try again"
        is_speaking = False

def play_audio_response(audio_data):
    """Play audio response from KAIRA"""
    global is_speaking, status
    
    is_speaking = True
    status = "🔊 KAIRA speaking..."
    
    try:
        # Save to temporary file
        temp_path = Path("temp_response.wav")
        temp_path.write_bytes(audio_data)
        
        # Play using pygame mixer
        pygame.mixer.init()
        pygame.mixer.music.load(str(temp_path))
        pygame.mixer.music.play()
        
        # Wait for playback to finish
        while pygame.mixer.music.get_busy():
            pygame.time.Clock().tick(10)
            # Keep updating display during playback
            handle_display_during_playback()
        
        temp_path.unlink(missing_ok=True)
        
    except Exception as e:
        print(f"❌ Audio playback error: {e}")
    
    is_speaking = False
    status = "Press SPACE to speak"

def handle_display_during_playback():
    """Keep display updating while audio plays"""
    global mouth_open, mouth_timer, screen
    
    # Animate mouth
    mouth_timer += 1
    if mouth_timer > 8:
        mouth_open = not mouth_open
        mouth_timer = 0
    
    # Redraw
    screen.fill(BLACK)
    draw_ui()
    pygame.display.flip()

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
        # Open mouth (oval)
        pygame.draw.ellipse(screen, CYAN,
                           (x - mouth_width//2, mouth_y - mouth_height//2,
                            mouth_width, mouth_height), 3)
    else:
        # Smile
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

def draw_ui():
    """Draw the UI"""
    global screen
    
    # Header
    title = title_font.render("KAIRA", True, CYAN)
    title_rect = title.get_rect(center=(WINDOW_WIDTH // 2, 60))
    screen.blit(title, title_rect)
    
    subtitle = small_font.render("Voice AI Assistant", True, GRAY)
    subtitle_rect = subtitle.get_rect(center=(WINDOW_WIDTH // 2, 110))
    screen.blit(subtitle, subtitle_rect)
    
    # Face
    draw_face(WINDOW_WIDTH // 2, 300, 130)
    
    # Status with color
    if is_recording:
        status_color = RED
    elif is_speaking:
        status_color = BLUE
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
    
    # Voice indicator
    if is_recording:
        # Animated recording indicator
        for i in range(3):
            alpha = int(128 + 127 * (i / 3))
            size = 20 + i * 15
            s = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*RED, alpha), (size, size), size)
            screen.blit(s, (WINDOW_WIDTH // 2 - size, 450 - size))
    
    # Transcript
    if current_text:
        transcript_y = 480
        you_label = small_font.render("You said:", True, BLUE)
        screen.blit(you_label, (50, transcript_y))
        
        draw_text_wrapped(current_text, 50, transcript_y + 40, 
                         WINDOW_WIDTH - 100, WHITE, text_font)
    
    # Response
    if current_response:
        response_y = 560
        kaira_label = small_font.render("KAIRA:", True, GREEN)
        screen.blit(kaira_label, (50, response_y))
        
        draw_text_wrapped(current_response, 50, response_y + 40, 
                         WINDOW_WIDTH - 100, WHITE, text_font)
    
    # Instructions
    instructions = "HOLD SPACE to record (speak for 1-2 seconds) | RELEASE to send | ESC to exit"
    help_text = tiny_font.render(instructions, True, GRAY)
    screen.blit(help_text, (50, WINDOW_HEIGHT - 30))

def main():
    global screen, mouth_timer, mouth_open, is_recording, is_speaking, frames, stream, audio, recording_start_time, recording_duration
    
    print("="*70)
    print("🤖 KAIRA Voice Interface")
    print("="*70)
    
    # Initialize audio
    if not init_audio():
        print("❌ Cannot continue without audio!")
        return
    
    print("✅ Audio initialized")
    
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
        print("   Start it first: start_kaira.bat")
        return
    
    print()
    print("🎤 Voice Mode Active")
    print("   HOLD SPACE - Start recording")
    print("   RELEASE SPACE - Send to KAIRA")
    print("   ESC - Exit")
    print("="*70)
    print()
    
    running = True
    
    while running:
        # Record audio if recording
        if is_recording and stream:
            try:
                data = stream.read(CHUNK, exception_on_overflow=False)
                frames.append(data)
            except Exception as e:
                print(f"⚠️  Recording error: {e}")
        
        # Handle events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                
                elif event.key == pygame.K_SPACE:
                    if not is_recording and not is_speaking:
                        start_recording()
            
            elif event.type == pygame.KEYUP:
                if event.key == pygame.K_SPACE:
                    if is_recording:
                        stop_recording()
        
        # Animate mouth when speaking
        if is_speaking or is_recording:
            mouth_timer += 1
            if mouth_timer > 8:
                mouth_open = not mouth_open
                mouth_timer = 0
        
        # Draw everything
        screen.fill(BLACK)
        draw_ui()
        
        # Update display
        pygame.display.flip()
        clock.tick(FPS)
    
    # Cleanup
    if stream:
        stream.stop_stream()
        stream.close()
    if audio:
        audio.terminate()
    
    pygame.quit()
    print("\n👋 KAIRA Voice closed. Goodbye!")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Interrupted by user")
        if audio:
            audio.terminate()
        pygame.quit()
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        if audio:
            audio.terminate()
        pygame.quit()
