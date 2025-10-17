"""
KAIRA Robot Face - Pygame Implementation
Animated robot face with voice interaction capabilities
"""

import pygame
import numpy as np
import requests
import json
import tempfile
import os
import sounddevice as sd
import soundfile as sf
from scipy.io import wavfile
import threading
import time
from collections import deque

# Initialize Pygame
pygame.init()
pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)

# Screen setup
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("KAIRA - Robot Face")

# Colors
BLACK = (0, 0, 0)
CYAN = (6, 182, 212)
RED = (239, 68, 68)
GREEN = (34, 197, 94)
WHITE = (255, 255, 255)
GRAY = (107, 114, 128)

# Service URLs
STT_URL = "http://localhost:8001"
LLM_URL = "http://localhost:8003"
TTS_URL = "http://localhost:8004"

# Expression definitions
EXPRESSIONS = {
    'neutral': {
        'left_eye': [(0.22, 0.30), (0.22, 0.50), (0.42, 0.50), (0.42, 0.30)],
        'right_eye': [(0.58, 0.30), (0.58, 0.50), (0.78, 0.50), (0.78, 0.30)],
        'mouth': [(0.40, 0.78), (0.60, 0.78)],
        'mouth_type': 'line'
    },
    'happy': {
        'left_eye': [(0.22, 0.50), (0.28, 0.40), (0.38, 0.40), (0.42, 0.50)],
        'right_eye': [(0.58, 0.50), (0.64, 0.40), (0.74, 0.40), (0.78, 0.50)],
        'mouth': [(0.40, 0.72), (0.50, 0.82), (0.60, 0.72)],
        'mouth_type': 'curve_up'
    },
    'sad': {
        'left_eye': [(0.22, 0.35), (0.28, 0.45), (0.38, 0.45), (0.42, 0.35)],
        'right_eye': [(0.58, 0.35), (0.64, 0.45), (0.74, 0.45), (0.78, 0.35)],
        'mouth': [(0.40, 0.82), (0.50, 0.72), (0.60, 0.82)],
        'mouth_type': 'curve_down'
    },
    'surprised': {
        'left_eye': [(0.22, 0.30), (0.22, 0.50), (0.42, 0.50), (0.42, 0.30)],
        'right_eye': [(0.58, 0.30), (0.58, 0.50), (0.78, 0.50), (0.78, 0.30)],
        'mouth': [(0.47, 0.75), (0.53, 0.75), (0.53, 0.81), (0.47, 0.81)],
        'mouth_type': 'oval'
    },
    'angry': {
        'left_eye': [(0.15, 0.35), (0.20, 0.50), (0.40, 0.50), (0.45, 0.35)],
        'right_eye': [(0.55, 0.35), (0.60, 0.50), (0.80, 0.50), (0.85, 0.35)],
        'mouth': [(0.48, 0.80), (0.52, 0.80)],
        'mouth_type': 'small_line'
    }
}


class RobotFace:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.expression = 'neutral'
        self.target_expression = 'neutral'
        self.blink_timer = 0
        self.is_blinking = False
        self.blink_duration = 0.15
        self.next_blink = np.random.uniform(2, 6)
        self.mouth_openness = 0
        self.target_mouth = 0
        self.animation_progress = 0
        
    def set_expression(self, expr):
        if expr in EXPRESSIONS:
            self.target_expression = expr
            self.animation_progress = 0
            
    def update(self, dt):
        # Handle blinking
        self.blink_timer += dt
        if self.blink_timer >= self.next_blink and not self.is_blinking:
            self.is_blinking = True
            self.blink_timer = 0
        
        if self.is_blinking:
            if self.blink_timer >= self.blink_duration:
                self.is_blinking = False
                self.blink_timer = 0
                self.next_blink = np.random.uniform(2, 6)
        
        # Animate expression transitions
        if self.expression != self.target_expression:
            self.animation_progress = min(1.0, self.animation_progress + dt * 3)
            if self.animation_progress >= 1.0:
                self.expression = self.target_expression
                self.animation_progress = 0
        
        # Smooth mouth animation
        self.mouth_openness += (self.target_mouth - self.mouth_openness) * dt * 10
        
    def interpolate_points(self, points1, points2, t):
        """Interpolate between two sets of points"""
        result = []
        for p1, p2 in zip(points1, points2):
            x = p1[0] + (p2[0] - p1[0]) * t
            y = p1[1] + (p2[1] - p1[1]) * t
            result.append((x, y))
        return result
    
    def draw(self, surface):
        # Get current and target expression data
        current_expr = EXPRESSIONS[self.expression]
        target_expr = EXPRESSIONS[self.target_expression]
        
        # Interpolate if animating
        t = self.animation_progress
        
        # Calculate eye positions
        left_eye = self.interpolate_points(
            current_expr['left_eye'], 
            target_expr['left_eye'], 
            t
        )
        right_eye = self.interpolate_points(
            current_expr['right_eye'], 
            target_expr['right_eye'], 
            t
        )
        
        # Convert to screen coordinates
        left_eye_points = [(int(x * self.width), int(y * self.height)) for x, y in left_eye]
        right_eye_points = [(int(x * self.width), int(y * self.height)) for x, y in right_eye]
        
        # Draw eyes
        if not self.is_blinking:
            pygame.draw.polygon(surface, CYAN, left_eye_points)
            pygame.draw.polygon(surface, CYAN, right_eye_points)
        else:
            # Draw thin lines for blinking
            pygame.draw.line(surface, CYAN, left_eye_points[0], left_eye_points[2], 3)
            pygame.draw.line(surface, CYAN, right_eye_points[0], right_eye_points[2], 3)
        
        # Draw mouth
        mouth_points = self.interpolate_points(
            current_expr['mouth'], 
            target_expr['mouth'], 
            t
        )
        mouth_screen = [(int(x * self.width), int(y * self.height)) for x, y in mouth_points]
        
        mouth_type = target_expr['mouth_type']
        
        if mouth_type == 'line' or mouth_type == 'small_line':
            # Scale mouth openness
            center_y = mouth_screen[0][1]
            scale = 1 + self.mouth_openness * 0.5
            scaled_mouth = [(x, int(center_y + (y - center_y) * scale)) for x, y in mouth_screen]
            pygame.draw.line(surface, CYAN, scaled_mouth[0], scaled_mouth[1], 3)
            
        elif mouth_type == 'curve_up' or mouth_type == 'curve_down':
            # Draw curved mouth with scaling
            if len(mouth_screen) >= 3:
                center_y = mouth_screen[1][1]
                scale = 1 + self.mouth_openness * 0.5
                scaled_mouth = [(x, int(center_y + (y - center_y) * scale)) for x, y in mouth_screen]
                pygame.draw.lines(surface, CYAN, False, scaled_mouth, 3)
                
        elif mouth_type == 'oval':
            # Draw oval mouth that opens wider
            if len(mouth_screen) >= 4:
                center_x = (mouth_screen[0][0] + mouth_screen[1][0]) // 2
                center_y = (mouth_screen[0][1] + mouth_screen[2][1]) // 2
                width = abs(mouth_screen[1][0] - mouth_screen[0][0])
                height = abs(mouth_screen[2][1] - mouth_screen[0][1]) * (1 + self.mouth_openness)
                
                rect = pygame.Rect(center_x - width//2, center_y - height//2, width, height)
                pygame.draw.ellipse(surface, CYAN, rect, 3)


class VoiceInterface:
    def __init__(self):
        self.is_listening = False
        self.is_speaking = False
        self.is_processing = False
        self.status = "Ready"
        self.transcript = ""
        self.response_text = ""
        self.error = ""
        self.audio_buffer = deque(maxlen=100)
        self.recording_data = []
        self.sample_rate = 16000
        
    def start_listening(self):
        self.is_listening = True
        self.status = "Listening..."
        self.error = ""
        self.recording_data = []
        self.transcript = ""
        self.response_text = ""
        
        def audio_callback(indata, frames, time_info, status):
            if self.is_listening:
                self.recording_data.append(indata.copy())
        
        self.stream = sd.InputStream(
            channels=1,
            samplerate=self.sample_rate,
            callback=audio_callback
        )
        self.stream.start()
        
    def stop_listening(self):
        if not self.is_listening:
            return
            
        self.is_listening = False
        self.stream.stop()
        self.stream.close()
        
        if len(self.recording_data) == 0:
            self.status = "No audio recorded"
            return
        
        # Process the recording
        threading.Thread(target=self._process_audio, daemon=True).start()
        
    def _process_audio(self):
        try:
            self.status = "Processing..."
            self.is_processing = True
            
            # Combine recorded chunks
            audio_data = np.concatenate(self.recording_data, axis=0)
            
            # Save to temporary WAV file
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
                temp_path = f.name
                wavfile.write(temp_path, self.sample_rate, audio_data)
            
            # Send to STT service
            with open(temp_path, 'rb') as audio_file:
                files = {'file': ('recording.wav', audio_file, 'audio/wav')}
                response = requests.post(f"{STT_URL}/transcribe", files=files, timeout=30)
            
            os.unlink(temp_path)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success') and data.get('text'):
                    self.transcript = data['text']
                    self._get_llm_response(self.transcript)
                else:
                    self.error = "Could not understand audio"
                    self.status = "Ready"
                    self.is_processing = False
            else:
                self.error = "Transcription failed"
                self.status = "Ready"
                self.is_processing = False
                
        except Exception as e:
            print(f"Audio processing error: {e}")
            self.error = f"Error: {str(e)}"
            self.status = "Ready"
            self.is_processing = False
            
    def _get_llm_response(self, text):
        try:
            self.status = "Thinking..."
            
            payload = {
                "message": text,
                "temperature": 0.7,
                "max_tokens": 1000
            }
            
            response = requests.post(
                f"{LLM_URL}/chat",
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success') and data.get('response'):
                    self.response_text = data['response']
                    self._speak_response(self.response_text)
                else:
                    self.error = "Failed to get response"
                    self.status = "Ready"
                    self.is_processing = False
            else:
                self.error = "AI request failed"
                self.status = "Ready"
                self.is_processing = False
                
        except Exception as e:
            print(f"LLM error: {e}")
            self.error = f"AI Error: {str(e)}"
            self.status = "Ready"
            self.is_processing = False
            
    def _speak_response(self, text):
        try:
            self.status = "Speaking..."
            self.is_speaking = True
            
            payload = {"text": text}
            response = requests.post(
                f"{TTS_URL}/synthesize_realtime",
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                # Save audio to temporary file
                with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
                    temp_path = f.name
                    f.write(response.content)
                
                # Play audio using pygame
                pygame.mixer.music.load(temp_path)
                pygame.mixer.music.play()
                
                # Monitor playback and audio levels
                while pygame.mixer.music.get_busy():
                    time.sleep(0.1)
                
                os.unlink(temp_path)
                self.is_speaking = False
                self.status = "Ready"
                self.is_processing = False
            else:
                self.error = "Speech synthesis failed"
                self.is_speaking = False
                self.status = "Ready"
                self.is_processing = False
                
        except Exception as e:
            print(f"TTS error: {e}")
            self.error = f"Speech Error: {str(e)}"
            self.is_speaking = False
            self.status = "Ready"
            self.is_processing = False


def draw_text(surface, text, pos, font, color=WHITE, max_width=None):
    """Draw text with optional word wrapping"""
    if max_width:
        words = text.split(' ')
        lines = []
        current_line = []
        
        for word in words:
            current_line.append(word)
            test_text = ' '.join(current_line)
            if font.size(test_text)[0] > max_width:
                if len(current_line) > 1:
                    current_line.pop()
                    lines.append(' '.join(current_line))
                    current_line = [word]
                else:
                    lines.append(word)
                    current_line = []
        
        if current_line:
            lines.append(' '.join(current_line))
        
        y_offset = 0
        for line in lines:
            text_surface = font.render(line, True, color)
            surface.blit(text_surface, (pos[0], pos[1] + y_offset))
            y_offset += font.get_height() + 5
    else:
        text_surface = font.render(text, True, color)
        surface.blit(text_surface, pos)


def main():
    clock = pygame.time.Clock()
    running = True
    
    # Initialize components
    robot_face = RobotFace(SCREEN_WIDTH, SCREEN_HEIGHT)
    voice = VoiceInterface()
    
    # Fonts
    title_font = pygame.font.Font(None, 36)
    status_font = pygame.font.Font(None, 28)
    text_font = pygame.font.Font(None, 24)
    small_font = pygame.font.Font(None, 20)
    
    # Track spacebar state
    space_pressed = False
    
    print("KAIRA Robot Face Started")
    print("Controls:")
    print("  SPACE: Hold to talk")
    print("  1-5: Change expression (1=neutral, 2=happy, 3=sad, 4=surprised, 5=angry)")
    print("  Q: Quit")
    
    while running:
        dt = clock.tick(60) / 1000.0  # Delta time in seconds
        
        # Event handling
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_q:
                    running = False
                elif event.key == pygame.K_SPACE and not space_pressed and not voice.is_speaking:
                    space_pressed = True
                    voice.start_listening()
                    robot_face.set_expression('surprised')
                elif event.key == pygame.K_1:
                    robot_face.set_expression('neutral')
                elif event.key == pygame.K_2:
                    robot_face.set_expression('happy')
                elif event.key == pygame.K_3:
                    robot_face.set_expression('sad')
                elif event.key == pygame.K_4:
                    robot_face.set_expression('surprised')
                elif event.key == pygame.K_5:
                    robot_face.set_expression('angry')
                    
            elif event.type == pygame.KEYUP:
                if event.key == pygame.K_SPACE and space_pressed:
                    space_pressed = False
                    voice.stop_listening()
                    robot_face.set_expression('neutral')
                    
            elif event.type == pygame.VIDEORESIZE:
                robot_face.width = event.w
                robot_face.height = event.h
        
        # Update
        robot_face.update(dt)
        
        # Adjust expression based on state
        if voice.is_speaking:
            robot_face.set_expression('happy')
            # Simulate mouth movement while speaking
            robot_face.target_mouth = 0.5 + 0.5 * np.sin(time.time() * 10)
        elif voice.is_processing:
            robot_face.target_mouth = 0
        else:
            robot_face.target_mouth = 0
        
        # Draw
        screen.fill(BLACK)
        
        # Draw robot face
        robot_face.draw(screen)
        
        # Draw UI overlay
        overlay_height = 200
        overlay = pygame.Surface((SCREEN_WIDTH, overlay_height))
        overlay.set_alpha(200)
        overlay.fill((0, 0, 0))
        screen.blit(overlay, (0, 0))
        
        # Status indicator
        indicator_x = 20
        indicator_y = 20
        
        if voice.is_listening:
            pygame.draw.circle(screen, RED, (indicator_x, indicator_y), 8)
            status_text = "Listening..."
        elif voice.is_speaking:
            pygame.draw.circle(screen, GREEN, (indicator_x, indicator_y), 8)
            status_text = "Speaking..."
        elif voice.is_processing:
            pygame.draw.circle(screen, CYAN, (indicator_x, indicator_y), 8)
            status_text = voice.status
        else:
            pygame.draw.circle(screen, CYAN, (indicator_x, indicator_y), 8)
            status_text = "Ready"
        
        draw_text(screen, status_text, (indicator_x + 20, indicator_y - 10), status_font, CYAN)
        
        # Spacebar hint
        if not voice.is_listening and not voice.is_speaking and not voice.is_processing:
            hint_text = "[SPACE] Hold to talk"
            draw_text(screen, hint_text, (SCREEN_WIDTH - 200, 15), small_font, GRAY)
        
        # Transcript
        if voice.transcript:
            draw_text(screen, "You said:", (20, 60), small_font, CYAN)
            draw_text(screen, voice.transcript, (20, 85), text_font, WHITE, SCREEN_WIDTH - 40)
        
        # Response
        if voice.response_text:
            draw_text(screen, "KAIRA:", (20, 120), small_font, CYAN)
            draw_text(screen, voice.response_text, (20, 145), text_font, WHITE, SCREEN_WIDTH - 40)
        
        # Error
        if voice.error:
            draw_text(screen, voice.error, (20, SCREEN_HEIGHT - 40), text_font, RED)
        
        # Instructions at bottom
        if not voice.transcript and not voice.response_text:
            instructions = "Press and hold SPACEBAR to talk • Keys 1-5 to change expression • Q to quit"
            draw_text(screen, instructions, (SCREEN_WIDTH // 2 - 400, SCREEN_HEIGHT - 40), small_font, GRAY)
        
        pygame.display.flip()
    
    pygame.quit()


if __name__ == "__main__":
    main()
