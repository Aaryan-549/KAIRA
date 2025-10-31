"""
KAIRA Voice - Windows Speech Recognition
Uses Windows built-in speech + immediate playback
NO PyAudio issues!
"""

import pygame
import sys
import requests
import json
import time
from pathlib import Path
import threading
import subprocess
import tempfile

# Initialize Pygame
pygame.init()
pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=4096)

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

# State
current_text = ""
current_response = ""
status = "Press SPACE for voice input"
is_speaking = False
mouth_open = False
mouth_timer = 0
blink_timer = 0
is_blinking = False
processing = False

# Try Windows Speech Recognition
try:
    import speech_recognition as sr
    recognizer = sr.Recognizer()
    MIC_AVAILABLE = True
    print("✅ Speech recognition available")
except:
    MIC_AVAILABLE = False
    print("⚠️  speech_recognition not installed")
    print("   Install: pip install SpeechRecognition")

# Create window
screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
pygame.display.set_caption("KAIRA Voice - Windows Speech")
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
    
    # Head
    pygame.draw.circle(screen, DARK_GRAY, (x, y), size)
    pygame.draw.circle(screen, CYAN, (x, y), size, 4)
    
    # Eyes
    eye_y = y - 40
    eye_spacing = 60
    eye_width = 100
    eye_height = 30 if not is_blinking else 5
    
    pygame.draw.ellipse(screen, CYAN, 
                       (x - eye_spacing - eye_width//2, eye_y - eye_height//2, 
                        eye_width, eye_height), 3)
    if not is_blinking:
        pygame.draw.circle(screen, CYAN, (x - eye_spacing, eye_y), 12)
    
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
    
    # Blink
    blink_timer += 1
    if blink_timer > 180:
        is_blinking = not is_blinking
        if not is_blinking:
            blink_timer = 0

def listen_and_send():
    """Listen with Windows Speech Recognition and send to KAIRA"""
    global current_text, current_response, status, processing, is_speaking
    
    if not MIC_AVAILABLE:
        status = "Install: pip install SpeechRecognition"
        return
    
    processing = True
    status = "🎤 Listening... speak clearly!"
    
    try:
        print("\n🎤 Listening... (speak clearly for 3-5 seconds)")
        
        # Use default microphone
        with sr.Microphone() as source:
            # Adjust for ambient noise - longer duration for better accuracy
            print("   Adjusting for background noise...")
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            
            # Better settings for clearer recognition
            recognizer.energy_threshold = 4000  # Increase if room is noisy
            recognizer.dynamic_energy_threshold = True
            recognizer.pause_threshold = 0.8  # How long to wait for pause
            
            print("   Ready! Speak now...")
            status = "🎤 SPEAK NOW!"
            
            # Listen with longer timeout
            audio = recognizer.listen(source, timeout=10, phrase_time_limit=10)
        
        print("⚡ Recognizing speech...")
        status = "⚡ Recognizing..."
        
        # Use Google Speech Recognition (free, built-in)
        user_text = recognizer.recognize_google(audio)
        current_text = user_text
        
        print(f"👤 You said: {user_text}")
        status = "🧠 KAIRA thinking..."
        
        # Send to KAIRA with streaming response
        send_to_kaira_streaming(user_text)
        
    except sr.WaitTimeoutError:
        print("⚠️  No speech detected (timeout)")
        status = "Timeout - try again"
    except sr.UnknownValueError:
        print("⚠️  Could not understand audio")
        status = "Couldn't understand - try again"
    except sr.RequestError as e:
        print(f"❌ Recognition error: {e}")
        status = "Recognition error"
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        status = "Error"
    
    processing = False

def send_to_kaira_streaming(user_text):
    """Send to KAIRA and stream TTS as response is generated"""
    global current_response, status, is_speaking
    
    try:
        import ollama
        
        start_time = time.time()
        status = "🧠 Generating response..."
        
        # Stream from Ollama directly (no RAG for speed)
        ollama_model = "llama3.2:1b"
        
        # Build prompt with KAIRA context
        system_prompt = """You are KAIRA, the AI receptionist at Thapar Institute of Engineering & Technology.
Be helpful, concise, and friendly. Keep responses under 2-3 sentences.

Key Information:
- Director: Dr. Padmanabh Singh
- Location: Patiala, Punjab, India
- Website: thapar.edu"""
        
        print(f"💬 Streaming from {ollama_model}...")
        
        # Stream response
        stream = ollama.chat(
            model=ollama_model,
            messages=[
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_text}
            ],
            stream=True,
            options={
                'temperature': 0.7,
                'num_predict': 100,
                'num_ctx': 512
            }
        )
        
        # Collect response and synthesize chunks
        full_response = ""
        chunk_buffer = ""
        sentence_count = 0
        
        for chunk in stream:
            content = chunk['message']['content']
            full_response += content
            chunk_buffer += content
            
            # When we have a sentence, synthesize it immediately!
            if any(punct in chunk_buffer for punct in ['. ', '! ', '? ', '\n']):
                sentence = chunk_buffer.strip()
                if sentence:
                    print(f"🔊 Speaking: {sentence}")
                    
                    # Synthesize this chunk
                    status = f"🔊 Speaking sentence {sentence_count + 1}..."
                    synthesize_and_play_chunk(sentence, is_last=False)
                    sentence_count += 1
                
                chunk_buffer = ""
        
        # Speak any remaining text
        if chunk_buffer.strip():
            print(f"🔊 Speaking: {chunk_buffer}")
            synthesize_and_play_chunk(chunk_buffer.strip(), is_last=True)
        
        current_response = full_response.strip()
        elapsed = time.time() - start_time
        
        print(f"🤖 KAIRA: {current_response}")
        print(f"⚡ Total time: {elapsed:.2f}s (streamed!)")
        
        status = "Press SPACE to speak"
        
    except ImportError:
        print("⚠️  Ollama not available, using regular endpoint")
        # Fallback to regular method
        send_to_kaira_regular(user_text)
    except Exception as e:
        print(f"❌ Streaming error: {e}")
        # Fallback without traceback spam
        send_to_kaira_regular(user_text)

def send_to_kaira_regular(user_text):
    """Fallback: regular non-streaming method"""
    global current_response, status
    
    start_time = time.time()
    
    response = requests.post(
        f"{SERVER_URL}/chat",
        json={"message": user_text},
        timeout=15
    )
    
    if response.status_code == 200:
        data = response.json()
        response_text = data.get('response', 'No response')
        current_response = response_text
        
        elapsed = time.time() - start_time
        print(f"🤖 KAIRA: {response_text}")
        print(f"⚡ Response time: {elapsed:.2f}s")
        
        status = "🔊 Generating voice..."
        synthesize_and_play(response_text)
    else:
        current_response = "Error communicating with KAIRA"
        status = "Error"

def synthesize_and_play_chunk(text, is_last=False):
    """Synthesize and play a chunk of text immediately"""
    global is_speaking
    
    try:
        # Call TTS endpoint
        response = requests.post(
            f"{SERVER_URL}/synthesize_realtime",
            json={"text": text},
            timeout=5
        )
        
        if response.status_code == 200:
            # Save audio
            temp_path = Path(f"kaira_chunk_{time.time()}.wav")
            temp_path.write_bytes(response.content)
            
            # Play immediately
            is_speaking = True
            
            if not pygame.mixer.music.get_busy():
                # First chunk - initialize mixer
                pygame.mixer.quit()
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=4096)
            
            # Wait for previous chunk to finish
            while pygame.mixer.music.get_busy():
                pygame.time.Clock().tick(10)
            
            # Play this chunk
            pygame.mixer.music.load(str(temp_path))
            pygame.mixer.music.set_volume(1.0)
            pygame.mixer.music.play()
            
            # If last chunk, wait for completion
            if is_last:
                while pygame.mixer.music.get_busy():
                    pygame.time.Clock().tick(10)
                is_speaking = False
            
            # Cleanup
            try:
                temp_path.unlink()
            except:
                pass
        
    except Exception as e:
        print(f"❌ TTS chunk error: {e}")

def synthesize_and_play(text):
    """Synthesize speech and play immediately"""
    global is_speaking, status
    
    try:
        # Call TTS endpoint
        response = requests.post(
            f"{SERVER_URL}/synthesize_realtime",
            json={"text": text},
            timeout=10
        )
        
        if response.status_code == 200:
            # Save audio
            temp_path = Path("kaira_voice.wav")
            temp_path.write_bytes(response.content)
            
            # Play immediately
            is_speaking = True
            status = "🔊 KAIRA speaking..."
            
            # Reinit for clean playback
            pygame.mixer.quit()
            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=4096)
            
            pygame.mixer.music.load(str(temp_path))
            pygame.mixer.music.set_volume(1.0)
            pygame.mixer.music.play()
            
            print("🔊 Playing response...")
            
            # Wait for playback to finish
            while pygame.mixer.music.get_busy():
                pygame.time.Clock().tick(10)
            
            is_speaking = False
            status = "Press SPACE to speak"
        else:
            print("⚠️  TTS failed")
            status = "TTS error"
    
    except Exception as e:
        print(f"❌ TTS error: {e}")
        status = "TTS error"

def draw_ui():
    """Draw UI"""
    global screen, mouth_timer, mouth_open, is_speaking
    
    # Header
    title = title_font.render("KAIRA", True, CYAN)
    screen.blit(title, title.get_rect(center=(WINDOW_WIDTH // 2, 60)))
    
    subtitle = small_font.render("Windows Speech Recognition", True, GRAY)
    screen.blit(subtitle, subtitle.get_rect(center=(WINDOW_WIDTH // 2, 110)))
    
    # Face
    draw_face(WINDOW_WIDTH // 2, 300, 130)
    
    # Status
    if processing:
        status_color = BLUE
    elif is_speaking:
        status_color = ORANGE
    elif "Error" in status or "error" in status:
        status_color = RED
    else:
        status_color = GREEN
    
    pygame.draw.circle(screen, status_color, (50, 50), 15)
    status_label = small_font.render(status, True, status_color)
    screen.blit(status_label, (75, 35))
    
    # Animate mouth
    if is_speaking or pygame.mixer.music.get_busy():
        mouth_timer += 1
        if mouth_timer > 8:
            mouth_open = not mouth_open
            mouth_timer = 0
    
    # Instructions
    drop_y = 450
    drop_rect = pygame.Rect(100, drop_y, WINDOW_WIDTH - 200, 100)
    pygame.draw.rect(screen, DARK_GRAY, drop_rect, border_radius=10)
    pygame.draw.rect(screen, CYAN if not processing else GRAY, drop_rect, 3, border_radius=10)
    
    instr = "🎤 Press SPACE to speak" if MIC_AVAILABLE else "Install SpeechRecognition"
    drop_label = text_font.render(instr, True, CYAN if not processing else GRAY)
    screen.blit(drop_label, drop_label.get_rect(center=drop_rect.center))
    
    # Transcript
    if current_text:
        you_label = small_font.render("You:", True, BLUE)
        screen.blit(you_label, (50, 570))
        
        text_display = current_text[:70] + "..." if len(current_text) > 70 else current_text
        text_surface = text_font.render(text_display, True, WHITE)
        screen.blit(text_surface, (120, 570))
    
    # Response
    if current_response:
        kaira_label = small_font.render("KAIRA:", True, GREEN)
        screen.blit(kaira_label, (50, 620))
        
        resp_display = current_response[:65] + "..." if len(current_response) > 65 else current_response
        resp_surface = text_font.render(resp_display, True, WHITE)
        screen.blit(resp_surface, (140, 620))
    
    # Help
    help_text = tiny_font.render("SPACE = speak | ESC = exit", True, GRAY)
    screen.blit(help_text, (50, WINDOW_HEIGHT - 30))

def main():
    global screen, processing, is_speaking, status
    
    print("="*70)
    print("🤖 KAIRA - Windows Speech Recognition")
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
        return
    
    print()
    if MIC_AVAILABLE:
        print("🎤 Press SPACE to start listening")
        print("   Speak clearly when prompted")
    else:
        print("❌ Install: pip install SpeechRecognition")
    print("="*70)
    print()
    
    running = True
    
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    if not processing and MIC_AVAILABLE:
                        # Run in thread
                        thread = threading.Thread(target=listen_and_send)
                        thread.daemon = True
                        thread.start()
        
        # Draw
        screen.fill(BLACK)
        draw_ui()
        pygame.display.flip()
        clock.tick(FPS)
    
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
