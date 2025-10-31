"""
KAIRA Speaking Face - Safe Version
Won't hang PC - tests audio before using it
Falls back to text mode if audio unavailable
"""

import pygame
import sys
import requests
import json
import time
from pathlib import Path

# Try to import audio (optional)
try:
    import pyaudio
    import wave
    AUDIO_AVAILABLE = True
except:
    AUDIO_AVAILABLE = False
    print("⚠️  PyAudio not available - using text-only mode")

# Initialize Pygame
pygame.init()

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

# Create window
screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
pygame.display.set_caption("KAIRA v2.0 - AI Assistant")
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
status = "Ready"
is_speaking = False
mouth_open = False
mouth_timer = 0
blink_timer = 0
is_blinking = False

# Audio
audio_obj = None
recording = False
recorded_frames = []

def test_audio():
    """Safely test if audio is available"""
    if not AUDIO_AVAILABLE:
        return False
    
    try:
        p = pyaudio.PyAudio()
        # Try to get default input device
        info = p.get_default_input_device_info()
        p.terminate()
        return True
    except Exception as e:
        print(f"⚠️  Audio test failed: {e}")
        return False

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
    if blink_timer > 180:  # Blink every 3 seconds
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
    
    for i, line in enumerate(lines[:4]):  # Max 4 lines
        text_surface = font.render(line.strip(), True, color)
        screen.blit(text_surface, (x, y + i * 45))

def test_connection():
    """Check if KAIRA server is running"""
    try:
        response = requests.get(f"{SERVER_URL}/health", timeout=2)
        return response.status_code == 200
    except:
        return False

def send_message(text):
    """Send text message to KAIRA"""
    global current_response, status, is_speaking
    
    status = "Thinking..."
    is_speaking = True
    
    try:
        response = requests.post(
            f"{SERVER_URL}/chat",
            json={"message": text},
            timeout=15
        )
        
        if response.status_code == 200:
            data = response.json()
            current_response = data.get('response', 'No response')
            status = "Ready"
        else:
            current_response = "Error: Could not get response"
            status = "Error"
        
        # Keep speaking animation for a bit
        is_speaking = True
        
    except Exception as e:
        current_response = f"Error: {str(e)}"
        status = "Error"
        is_speaking = False

def main():
    global current_text, current_response, status, is_speaking, mouth_open, mouth_timer, screen
    
    print("="*70)
    print("🤖 KAIRA Speaking Face v2.0")
    print("="*70)
    
    # Test audio
    has_audio = test_audio()
    if has_audio:
        print("✅ Audio system available")
        mode = "Voice + Text"
    else:
        print("⚠️  Audio not available - using TEXT mode only")
        mode = "Text Only"
    
    # Check server
    if test_connection():
        print("✅ Connected to KAIRA server")
    else:
        print("❌ KAIRA server not running!")
        print("   Start it first: start_kaira.bat")
    
    print()
    print("Controls:")
    print("  TYPE: Enter your message")
    print("  ENTER: Send message to KAIRA")
    print("  F: Toggle fullscreen")
    print("  ESC: Exit")
    print("="*70)
    print()
    
    running = True
    fullscreen = False
    
    while running:
        # Handle events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                
                elif event.key == pygame.K_f:
                    fullscreen = not fullscreen
                    if fullscreen:
                        screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                    else:
                        screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
                
                elif event.key == pygame.K_RETURN:
                    if current_text.strip():
                        print(f"\n👤 You: {current_text}")
                        send_message(current_text)
                        print(f"🤖 KAIRA: {current_response}")
                        current_text = ""
                
                elif event.key == pygame.K_BACKSPACE:
                    current_text = current_text[:-1]
                
                else:
                    if event.unicode.isprintable() and len(current_text) < 200:
                        current_text += event.unicode
        
        # Animate mouth when speaking
        if is_speaking:
            mouth_timer += 1
            if mouth_timer > 8:
                mouth_open = not mouth_open
                mouth_timer = 0
            # Stop speaking animation after response is done
            if status == "Ready" and mouth_timer > 30:
                is_speaking = False
                mouth_open = False
        
        # Draw everything
        screen.fill(BLACK)
        
        # Header
        title = title_font.render("KAIRA", True, CYAN)
        title_rect = title.get_rect(center=(WINDOW_WIDTH // 2, 60))
        screen.blit(title, title_rect)
        
        subtitle = small_font.render("AI Assistant for Thapar University", True, GRAY)
        subtitle_rect = subtitle.get_rect(center=(WINDOW_WIDTH // 2, 110))
        screen.blit(subtitle, subtitle_rect)
        
        # Face
        draw_face(WINDOW_WIDTH // 2, 300, 130)
        
        # Status indicator
        status_color = GREEN if status == "Ready" else (BLUE if status == "Thinking..." else RED)
        pygame.draw.circle(screen, status_color, (50, 50), 15)
        status_label = small_font.render(status, True, status_color)
        screen.blit(status_label, (75, 35))
        
        # Mode indicator
        mode_label = tiny_font.render(f"Mode: {mode}", True, GRAY)
        screen.blit(mode_label, (WINDOW_WIDTH - 200, 40))
        
        # Input area
        input_y = 480
        input_label = small_font.render("Your message:", True, WHITE)
        screen.blit(input_label, (50, input_y))
        
        # Input box
        input_box = pygame.Rect(50, input_y + 40, WINDOW_WIDTH - 100, 50)
        pygame.draw.rect(screen, DARK_GRAY, input_box)
        pygame.draw.rect(screen, CYAN if current_text else GRAY, input_box, 2)
        
        # Current text
        if current_text:
            # Show last part if too long
            display_text = current_text if len(current_text) < 60 else "..." + current_text[-60:]
            input_surface = text_font.render(display_text, True, WHITE)
            screen.blit(input_surface, (65, input_y + 50))
        else:
            placeholder = tiny_font.render("Type here and press ENTER...", True, GRAY)
            screen.blit(placeholder, (65, input_y + 55))
        
        # Response area
        if current_response:
            response_y = 560
            response_label = small_font.render("KAIRA says:", True, GREEN)
            screen.blit(response_label, (50, response_y))
            
            draw_text_wrapped(current_response, 50, response_y + 40, 
                            WINDOW_WIDTH - 100, WHITE, text_font)
        
        # Instructions
        help_text = tiny_font.render("Press F for fullscreen | ESC to exit", True, GRAY)
        screen.blit(help_text, (50, WINDOW_HEIGHT - 30))
        
        # Update display
        pygame.display.flip()
        clock.tick(FPS)
    
    pygame.quit()
    print("\n👋 KAIRA closed. Goodbye!")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 KAIRA closed by user")
        pygame.quit()
