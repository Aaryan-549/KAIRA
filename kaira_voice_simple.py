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
pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=8192)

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
acknowledgment_cache = {}  # Cache acknowledgment audio files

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
    """Draw KAIRA's animated face - clean and friendly"""
    global mouth_open, blink_timer, is_blinking
    
    # Subtle glow effect
    for i in range(2):
        alpha = 20 - i * 8
        glow_size = size + (i * 8)
        s = pygame.Surface((glow_size * 2, glow_size * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*CYAN, alpha), (glow_size, glow_size), glow_size)
        screen.blit(s, (x - glow_size, y - glow_size))
    
    # Head - solid and clean
    pygame.draw.circle(screen, DARK_GRAY, (x, y), size)
    pygame.draw.circle(screen, CYAN, (x, y), size, 3)
    
    # Eyes - friendly and smooth
    eye_y = y - 35
    eye_spacing = 50
    eye_width = 80
    eye_height = 25 if not is_blinking else 3
    
    # Left eye
    pygame.draw.ellipse(screen, CYAN, 
                       (x - eye_spacing - eye_width//2, eye_y - eye_height//2, 
                        eye_width, eye_height), 0)  # Filled instead of outline
    
    # Right eye
    pygame.draw.ellipse(screen, CYAN,
                       (x + eye_spacing - eye_width//2, eye_y - eye_height//2,
                        eye_width, eye_height), 0)  # Filled
    
    # Mouth - friendly smile
    mouth_y = y + 45
    mouth_width = 100
    
    if is_speaking or mouth_open:
        # Open mouth - talking
        mouth_height = 45
        pygame.draw.ellipse(screen, CYAN,
                           (x - mouth_width//2, mouth_y - mouth_height//2,
                            mouth_width, mouth_height), 3)
    else:
        # Closed mouth - gentle smile
        mouth_rect = pygame.Rect(x - mouth_width//2, mouth_y - 3, mouth_width, 6)
        pygame.draw.rect(screen, CYAN, mouth_rect, border_radius=3)
    
    # Blink animation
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
    status = "🎤 SPEAK NOW!"
    
    try:
        print("\n🎤 LISTENING NOW - Speak clearly!")
        
        # Use default microphone with better settings
        with sr.Microphone(sample_rate=48000, chunk_size=2048) as source:
            # Minimal noise adjustment to start faster
            print("   🎤 Adjusting... speak in 1 second!")
            recognizer.adjust_for_ambient_noise(source, duration=0.3)
            
            # MUCH more sensitive settings to catch all words
            recognizer.energy_threshold = 200  # Very sensitive (was 300)
            recognizer.dynamic_energy_threshold = False  # Keep consistent
            recognizer.pause_threshold = 1.5  # Wait longer for complete sentences
            recognizer.phrase_threshold = 0.2  # Start recording quickly
            recognizer.non_speaking_duration = 0.8  # More silence tolerance
            
            print("   🎤 RECORDING NOW - Keep talking!")
            
            # Listen with longer phrase limit for full sentences
            audio = recognizer.listen(source, timeout=12, phrase_time_limit=20)
        
        print("⚡ Recognizing speech...")
        status = "⚡ Recognizing..."
        
        # Use Google Speech Recognition (free, built-in)
        user_text = recognizer.recognize_google(audio)
        current_text = user_text
        
        print(f"👤 You said: {user_text}")
        
        # IMMEDIATE ACKNOWLEDGMENT - Play while processing!
        play_acknowledgment()
        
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

def play_acknowledgment():
    """Play a quick acknowledgment sound/phrase while processing - ASYNC (doesn't add to total time!)"""
    global is_speaking, status, acknowledgment_cache
    
    import random
    
    # Longer, more natural acknowledgment phrases
    acknowledgments = [
        "Let me check that for you.",
        "One moment, I'll help you with that.",
        "Just a second, looking that up.",
        "Sure, let me find that information.",
        "Absolutely, give me just a moment.",
    ]
    
    # Pick random acknowledgment
    ack_text = random.choice(acknowledgments)
    
    print(f"💬 KAIRA: {ack_text}")
    status = f"🔊 {ack_text}"
    
    # Play asynchronously in a separate thread so it doesn't block!
    def play_async():
        try:
            # Check if we have this cached
            if ack_text in acknowledgment_cache:
                # Use cached audio - INSTANT!
                cached_path = acknowledgment_cache[ack_text]
                if cached_path.exists():
                    print("  ⚡ Playing cached acknowledgment (async)")
                    
                    # Create a temporary mixer channel for acknowledgment
                    # This allows it to play while processing continues
                    sound = pygame.mixer.Sound(str(cached_path))
                    sound.play()
                    return
            
            # Not cached - generate and cache for next time
            response = requests.post(
                f"{SERVER_URL}/synthesize_realtime",
                json={"text": ack_text},
                timeout=5
            )
            
            if response.status_code == 200:
                # Save to cache directory
                cache_path = Path(f"cache_ack_{hash(ack_text)}.wav")
                cache_path.write_bytes(response.content)
                
                # Cache it
                acknowledgment_cache[ack_text] = cache_path
                
                # Play using Sound (not music) so it doesn't block
                sound = pygame.mixer.Sound(str(cache_path))
                sound.play()
        
        except Exception as e:
            print(f"⚠️  Acknowledgment skipped: {e}")
    
    # Start playback in background thread - DOESN'T BLOCK!
    threading.Thread(target=play_async, daemon=True).start()

def send_to_kaira_streaming(user_text):
    """Send to KAIRA - Streaming version for better UX"""
    global current_response, status, is_speaking
    
    try:
        import ollama
        
        start_time = time.time()
        status = "🧠 Generating response..."
        
        # Use FAST model with NORMAL responses
        ollama_model = "llama3.2:1b"
        
        # Better prompt for conversational responses
        system_prompt = """You are KAIRA, the friendly AI receptionist at Thapar Institute of Engineering & Technology in Patiala, Punjab, India.

GUIDELINES:
- Answer in 2-4 sentences (natural conversation length)
- Be warm, helpful, and professional
- Provide specific information when you have it
- If you don't know something, offer to help find the information
- Keep it conversational and friendly

KEY INFORMATION:
- Director: Dr. Padmanabh Singh
- Location: Patiala, Punjab, India
- Website: thapar.edu
- You help with directions, general queries, and routing questions

Be conversational and helpful!"""
        
        print(f"💬 Streaming from {ollama_model}...")
        
        # STREAMING for better UX (speak while generating!)
        stream = ollama.chat(
            model=ollama_model,
            messages=[
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_text}
            ],
            stream=True,
            options={
                'temperature': 0.7,  # Natural responses
                'num_predict': 120,  # Longer responses (was 30)
                'num_ctx': 1024,
                'top_p': 0.9,
                'top_k': 40
            }
        )
        
        # Stream and speak in intelligent chunks
        full_response = ""
        chunk_buffer = ""
        sentence_count = 0
        
        for chunk in stream:
            content = chunk['message']['content']
            full_response += content
            chunk_buffer += content
            print(content, end='', flush=True)
            
            # Speak when we have a complete sentence
            if ('. ' in chunk_buffer or '! ' in chunk_buffer or '? ' in chunk_buffer):
                sentences = chunk_buffer.split('. ')
                
                # Speak complete sentences, keep incomplete one in buffer
                for i, sentence in enumerate(sentences[:-1]):
                    sentence = sentence.strip() + '.'
                    if len(sentence) > 10:  # Only speak meaningful sentences
                        sentence_count += 1
                        print(f"\n🔊 Speaking sentence {sentence_count}...")
                        status = f"🔊 Speaking part {sentence_count}..."
                        
                        # Speak while continuing to generate
                        synthesize_and_play_async(sentence, is_last=False)
                
                # Keep the last incomplete sentence
                chunk_buffer = sentences[-1] if sentences else ""
        
        print()  # New line
        
        # Speak any remaining text
        if chunk_buffer.strip() and len(chunk_buffer.strip()) > 5:
            print(f"🔊 Speaking final part...")
            synthesize_and_play_async(chunk_buffer.strip(), is_last=True)
        
        # Wait for all audio to finish
        while is_speaking or pygame.mixer.music.get_busy():
            pygame.time.Clock().tick(30)
        
        current_response = full_response.strip()
        elapsed = time.time() - start_time
        
        print(f"🤖 KAIRA: {current_response}")
        print(f"⚡ Total time: {elapsed:.2f}s (streamed!)")
        
        status = "Press SPACE to speak"
        
    except ImportError:
        print("⚠️  Ollama not available, using regular endpoint")
        send_to_kaira_regular(user_text)
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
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

def synthesize_and_play_async(text, is_last=False):
    """Synthesize and queue audio for async playback during streaming"""
    global is_speaking
    
    try:
        # Call TTS endpoint
        response = requests.post(
            f"{SERVER_URL}/synthesize_realtime",
            json={"text": text},
            timeout=8
        )
        
        if response.status_code == 200:
            # Save with unique timestamp
            temp_path = Path(f"kaira_stream_{int(time.time()*1000000)}.wav")
            temp_path.write_bytes(response.content)
            
            is_speaking = True
            
            # Wait for previous audio to finish
            while pygame.mixer.music.get_busy():
                pygame.time.Clock().tick(30)
            
            # Small gap between sentences
            pygame.time.wait(100)
            
            # Play this chunk
            pygame.mixer.music.load(str(temp_path))
            pygame.mixer.music.set_volume(1.0)
            pygame.mixer.music.play()
            
            # If last chunk, mark as complete after playing
            if is_last:
                while pygame.mixer.music.get_busy():
                    pygame.time.Clock().tick(30)
                is_speaking = False
            
            # Cleanup in background
            def cleanup():
                pygame.time.wait(500)
                try:
                    temp_path.unlink()
                except:
                    pass
            
            threading.Thread(target=cleanup, daemon=True).start()
        
    except Exception as e:
        print(f"❌ TTS async error: {e}")

def synthesize_and_play(text):
    """Synthesize speech and play immediately - OPTIMIZED VERSION"""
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
            temp_path = Path(f"kaira_tts_{int(time.time()*1000)}.wav")
            temp_path.write_bytes(response.content)
            
            # Play immediately - NO MIXER REINIT (causes audio device errors!)
            is_speaking = True
            status = "🔊 KAIRA speaking..."
            
            # Just load and play - keep mixer running
            pygame.mixer.music.load(str(temp_path))
            pygame.mixer.music.set_volume(1.0)
            pygame.mixer.music.play()
            
            print("🔊 Playing response...")
            
            # Wait for playback to finish
            while pygame.mixer.music.get_busy():
                pygame.time.Clock().tick(30)  # Faster polling
            
            is_speaking = False
            status = "Press SPACE to speak"
            
            # Cleanup
            pygame.mixer.music.unload()
            pygame.time.wait(100)
            
            try:
                temp_path.unlink()
            except:
                pass  # File might still be locked, that's okay
        else:
            print(f"⚠️  TTS failed: {response.status_code}")
            status = "TTS error"
    
    except Exception as e:
        print(f"❌ TTS error: {e}")
        status = "TTS error"

def draw_ui():
    """Draw UI"""
    global screen, mouth_timer, mouth_open, is_speaking
    
    # Clean background
    screen.fill(BLACK)
    
    # Header with glow
    title = title_font.render("KAIRA", True, CYAN)
    screen.blit(title, title.get_rect(center=(WINDOW_WIDTH // 2, 60)))
    
    subtitle = small_font.render("AI Voice Assistant", True, GRAY)
    screen.blit(subtitle, subtitle.get_rect(center=(WINDOW_WIDTH // 2, 110)))
    
    # Face - centered and smooth
    draw_face(WINDOW_WIDTH // 2, 280, 120)
    
    # Status indicator - cleaner design
    status_y = 180
    if processing:
        status_color = BLUE
        status_icon = "🎤"
    elif is_speaking or pygame.mixer.music.get_busy():
        status_color = ORANGE
        status_icon = "🔊"
    elif "Error" in status or "error" in status:
        status_color = RED
        status_icon = "❌"
    else:
        status_color = GREEN
        status_icon = "✓"
    
    # Status text centered above face
    status_text = f"{status_icon} {status}"
    status_surface = text_font.render(status_text, True, status_color)
    screen.blit(status_surface, status_surface.get_rect(center=(WINDOW_WIDTH // 2, status_y)))
    
    # Animate mouth smoothly
    if is_speaking or pygame.mixer.music.get_busy():
        mouth_timer += 1
        if mouth_timer > 6:  # Faster animation
            mouth_open = not mouth_open
            mouth_timer = 0
    
    # Transcript area - cleaner boxes
    transcript_y = 450
    
    # Your text
    if current_text:
        text_box = pygame.Rect(50, transcript_y, WINDOW_WIDTH - 100, 50)
        pygame.draw.rect(screen, DARK_GRAY, text_box, border_radius=8)
        pygame.draw.rect(screen, BLUE, text_box, 2, border_radius=8)
        
        you_label = small_font.render("You:", True, BLUE)
        screen.blit(you_label, (65, transcript_y + 5))
        
        text_display = current_text[:80] + "..." if len(current_text) > 80 else current_text
        text_surface = small_font.render(text_display, True, WHITE)
        screen.blit(text_surface, (125, transcript_y + 15))
    
    # KAIRA's response
    if current_response:
        resp_y = transcript_y + 70
        resp_box = pygame.Rect(50, resp_y, WINDOW_WIDTH - 100, 50)
        pygame.draw.rect(screen, DARK_GRAY, resp_box, border_radius=8)
        pygame.draw.rect(screen, GREEN, resp_box, 2, border_radius=8)
        
        kaira_label = small_font.render("KAIRA:", True, GREEN)
        screen.blit(kaira_label, (65, resp_y + 5))
        
        resp_display = current_response[:75] + "..." if len(current_response) > 75 else current_response
        resp_surface = small_font.render(resp_display, True, WHITE)
        screen.blit(resp_surface, (145, resp_y + 15))
    
    # Help text at bottom
    help_text = small_font.render("Press SPACE to speak  •  ESC to exit", True, GRAY)
    screen.blit(help_text, help_text.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT - 30)))

def main():
    global screen, processing, is_speaking, status, acknowledgment_cache
    
    # Clean up any leftover audio files from previous runs
    print("🧹 Cleaning up old audio files...")
    for old_file in Path(".").glob("kaira_*.wav"):
        try:
            old_file.unlink()
            print(f"   Deleted: {old_file}")
        except:
            pass
    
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
    
    # Pre-cache acknowledgments for instant playback
    print("\n🔊 Pre-generating acknowledgment phrases...")
    ack_phrases = [
        "Let me check that for you.",
        "One moment, I'll help you with that.",
        "Just a second, looking that up.",
        "Sure, let me find that information.",
        "Absolutely, give me just a moment.",
    ]
    
    for phrase in ack_phrases:
        try:
            cache_path = Path(f"cache_ack_{hash(phrase)}.wav")
            
            if not cache_path.exists():  # Only generate if not cached
                resp = requests.post(
                    f"{SERVER_URL}/synthesize_realtime",
                    json={"text": phrase},
                    timeout=5
                )
                if resp.status_code == 200:
                    cache_path.write_bytes(resp.content)
                    acknowledgment_cache[phrase] = cache_path
                    print(f"   ✓ Cached: '{phrase}'")
            else:
                acknowledgment_cache[phrase] = cache_path
                print(f"   ✓ Found cached: '{phrase}'")
        except Exception as e:
            print(f"   ⚠️  Skipped '{phrase}': {e}")
    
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
