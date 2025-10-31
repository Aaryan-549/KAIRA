"""
KAIRA Speaking Face - Lightweight Version
Optimized to prevent PC hanging
"""

import pygame
import sys
import requests
import json
from pathlib import Path

# Initialize Pygame
pygame.init()

# Configuration
SERVER_URL = "http://localhost:8000"
WINDOW_WIDTH = 800
WINDOW_HEIGHT = 600
FPS = 30

# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GREEN = (0, 255, 0)
RED = (255, 0, 0)
BLUE = (100, 150, 255)
GRAY = (50, 50, 50)

# Create window
screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
pygame.display.set_caption("KAIRA - AI Assistant")
clock = pygame.time.Clock()

# Fonts
try:
    title_font = pygame.font.Font(None, 60)
    text_font = pygame.font.Font(None, 32)
    small_font = pygame.font.Font(None, 24)
except:
    title_font = pygame.font.SysFont('arial', 60)
    text_font = pygame.font.SysFont('arial', 32)
    small_font = pygame.font.SysFont('arial', 24)

# State
current_text = ""
current_response = ""
status = "Ready"
recording = False

def draw_face(mouth_open=False):
    """Draw KAIRA's animated face"""
    center_x = WINDOW_WIDTH // 2
    center_y = 250
    
    # Head (circle)
    pygame.draw.circle(screen, BLUE, (center_x, center_y), 120, 3)
    
    # Eyes
    eye_y = center_y - 30
    pygame.draw.circle(screen, WHITE, (center_x - 40, eye_y), 20)
    pygame.draw.circle(screen, WHITE, (center_x + 40, eye_y), 20)
    pygame.draw.circle(screen, BLACK, (center_x - 40, eye_y), 10)
    pygame.draw.circle(screen, BLACK, (center_x + 40, eye_y), 10)
    
    # Mouth
    mouth_y = center_y + 40
    if mouth_open:
        # Open mouth (talking)
        pygame.draw.ellipse(screen, WHITE, 
                          (center_x - 40, mouth_y - 20, 80, 40), 3)
    else:
        # Closed mouth (smiling)
        pygame.draw.arc(screen, WHITE, 
                       (center_x - 40, mouth_y - 30, 80, 40), 
                       3.14, 6.28, 3)

def draw_text_wrapped(text, y_start, max_width=700):
    """Draw text with word wrapping"""
    words = text.split(' ')
    lines = []
    current_line = ""
    
    for word in words:
        test_line = current_line + word + " "
        if text_font.size(test_line)[0] < max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = word + " "
    
    if current_line:
        lines.append(current_line)
    
    y = y_start
    for line in lines[:3]:  # Max 3 lines
        text_surface = text_font.render(line, True, WHITE)
        text_rect = text_surface.get_rect(center=(WINDOW_WIDTH // 2, y))
        screen.blit(text_surface, text_rect)
        y += 40

def test_connection():
    """Check if KAIRA server is running"""
    try:
        response = requests.get(f"{SERVER_URL}/health", timeout=2)
        return response.status_code == 200
    except:
        return False

def send_message(text):
    """Send text message to KAIRA"""
    global current_response, status
    
    status = "Thinking..."
    
    try:
        response = requests.post(
            f"{SERVER_URL}/chat",
            json={"message": text},
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            current_response = data.get('response', 'No response')
            status = "Ready"
            return True
        else:
            current_response = "Error: Could not get response"
            status = "Error"
            return False
            
    except Exception as e:
        current_response = f"Error: {str(e)}"
        status = "Error"
        return False

def main():
    global current_text, current_response, status, recording
    
    print("="*70)
    print("KAIRA Speaking Face - Lightweight Version")
    print("="*70)
    print()
    
    # Check server
    if not test_connection():
        print("❌ KAIRA server not running!")
        print("   Start it with: start_kaira.bat")
        print()
        print("Starting anyway (you can type and press ENTER to test)...")
    else:
        print("✅ Connected to KAIRA server")
    
    print()
    print("Controls:")
    print("  TYPE: Enter your message")
    print("  ENTER: Send message to KAIRA")
    print("  ESC: Exit")
    print("="*70)
    print()
    
    running = True
    mouth_open = False
    mouth_timer = 0
    
    while running:
        # Handle events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                
                elif event.key == pygame.K_RETURN:
                    if current_text.strip():
                        print(f"\n👤 You: {current_text}")
                        send_message(current_text)
                        print(f"🤖 KAIRA: {current_response}")
                        current_text = ""
                
                elif event.key == pygame.K_BACKSPACE:
                    current_text = current_text[:-1]
                
                else:
                    # Add character to text
                    if event.unicode.isprintable():
                        current_text += event.unicode
        
        # Animate mouth when there's a response
        if current_response and status == "Ready":
            mouth_timer += 1
            if mouth_timer > 15:
                mouth_open = not mouth_open
                mouth_timer = 0
        else:
            mouth_open = False
        
        # Draw everything
        screen.fill(BLACK)
        
        # Title
        title = title_font.render("KAIRA", True, GREEN)
        title_rect = title.get_rect(center=(WINDOW_WIDTH // 2, 50))
        screen.blit(title, title_rect)
        
        # Draw face
        draw_face(mouth_open)
        
        # Status
        status_color = GREEN if status == "Ready" else (BLUE if status == "Thinking..." else RED)
        status_text = small_font.render(f"Status: {status}", True, status_color)
        screen.blit(status_text, (20, 20))
        
        # Input area
        input_label = small_font.render("Your message:", True, WHITE)
        screen.blit(input_label, (50, 400))
        
        # Input box
        input_box = pygame.Rect(50, 430, WINDOW_WIDTH - 100, 40)
        pygame.draw.rect(screen, GRAY, input_box)
        pygame.draw.rect(screen, WHITE, input_box, 2)
        
        # Current text
        if current_text:
            input_surface = text_font.render(current_text[-30:], True, WHITE)
            screen.blit(input_surface, (60, 435))
        
        # Response area
        if current_response:
            response_label = small_font.render("KAIRA says:", True, GREEN)
            screen.blit(response_label, (50, 490))
            draw_text_wrapped(current_response, 520)
        
        # Instructions
        help_text = small_font.render("Press ESC to exit", True, GRAY)
        screen.blit(help_text, (WINDOW_WIDTH - 200, WINDOW_HEIGHT - 30))
        
        # Update display
        pygame.display.flip()
        clock.tick(FPS)
    
    pygame.quit()
    print("\n👋 KAIRA closed. Goodbye!")

if __name__ == "__main__":
    main()
