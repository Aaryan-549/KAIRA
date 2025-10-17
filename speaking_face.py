import pygame
import numpy as np
import pyaudio
import threading
import time
import os
import requests
import tempfile
from pathlib import Path
import json
import io
import wave
import sys

class KAIRAFace:
    def __init__(self, assets_folder="assets"):
        # Initialize pygame
        pygame.init()
        pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
        
        # Screen setup
        self.screen_width = 1200
        self.screen_height = 800
        self.screen = pygame.display.set_mode((self.screen_width, self.screen_height))
        pygame.display.set_caption("KAIRA - Knowledge-based Articulated Intelligent Robotic Assistant")
        
        # Assets folder
        self.assets_folder = Path(assets_folder)
        
        # Audio settings
        # Use 16 kHz and 16-bit integer samples for better STT compatibility
        self.chunk = 2048
        self.sample_rate = 16000
        self.channels = 1
        
        # Amplitude tracking for mouth sync
        self.current_amplitude = 0.0
        self.max_amplitude = 0.1
        self.normalized_amplitude = 0.0
        self.is_speaking = False
        self.is_listening = False
        
        # Audio stream for listening
        self.audio = None
        self.input_stream = None
        
        # Service URLs
        self.stt_url = "http://localhost:8001"
        self.tts_url = "http://localhost:8004" 
        self.llm_url = "http://localhost:8003"
        
        # Initialize audio
        self.init_audio()
        
        # Mouth position thresholds (normalized amplitude ranges)
        self.mouth_thresholds = [
            (0.0, 0.1),   # closed mouth
            (0.1, 0.3),   # slightly open
            (0.3, 0.5),   # medium open
            (0.5, 0.7),   # wide open
            (0.7, 0.9),   # very wide
            (0.9, 1.0),   # maximum open
        ]
        
        # Current mouth index
        self.current_mouth_index = 0
        
        # Conversation state
        self.conversation_history = []
        self.is_processing = False
        self.current_response = ""
        self.listening_for_wake_word = True
        self.wake_words = ["kaira", "kara", "cara", "kyra"]
        
        # Audio recording for STT
        self.recording = False
        self.recorded_frames = []
        
        # Clock for frame rate
        self.clock = pygame.time.Clock()
        
        # Font for UI
        try:
            self.font_large = pygame.font.Font(None, 48)
            self.font_medium = pygame.font.Font(None, 36)
            self.font_small = pygame.font.Font(None, 24)
        except:
            print("Warning: Could not load fonts, using default")
            self.font_large = pygame.font.SysFont('Arial', 48)
            self.font_medium = pygame.font.SysFont('Arial', 36)
            self.font_small = pygame.font.SysFont('Arial', 24)
        
        # UI state
        self.status_message = "Say 'KAIRA' to wake me up..."
        self.last_user_input = ""
        self.show_debug = True
        
        # Load assets after everything else is initialized
        self.load_assets()

    def init_audio(self):
        """Initialize audio with error handling"""
        try:
            self.audio = pyaudio.PyAudio()
            print("Audio system initialized successfully")

            # Print available audio devices for debugging microphone issues
            try:
                device_count = self.audio.get_device_count()
                print(f"Found {device_count} audio devices:")
                for i in range(device_count):
                    info = self.audio.get_device_info_by_index(i)
                    # Only print a concise summary to avoid huge logs
                    print(f"  [{i}] {info.get('name')} - inputs: {info.get('maxInputChannels')}, outputs: {info.get('maxOutputChannels')}")

                # Print default input device info if available
                try:
                    default_info = self.audio.get_default_input_device_info()
                    print(f"Default input device: {default_info.get('name')} (index {default_info.get('index')})")
                except Exception:
                    # get_default_input_device_info may raise on some systems
                    pass
            except Exception as e:
                print(f"Could not enumerate audio devices: {e}")
        except Exception as e:
            print(f"Error initializing audio: {e}")
            print("Audio features will be disabled")
            self.audio = None

    def load_assets(self):
        """Load assets with Windows-compatible fallback (no SVG)"""
        print("Loading assets (using generated graphics for Windows compatibility)...")
        
        # Create KAIRA-themed background
        self.background = pygame.Surface((self.screen_width, self.screen_height))
        self.background.fill((177, 170, 255))  # Light purple
        
        # Add KAIRA branding to background
        try:
            title_text = self.font_large.render("KAIRA", True, (255, 255, 255))
            subtitle_text = self.font_small.render("Knowledge-based Articulated Intelligent Robotic Assistant", True, (255, 255, 255))
            self.background.blit(title_text, (50, 50))
            self.background.blit(subtitle_text, (50, 100))
        except:
            pass
        
        # Create placeholder mouth positions (no SVG needed)
        self.mouth_images = []
        mouth_heights = [20, 35, 50, 70, 90, 110]  # Different mouth openings
        
        for i, height in enumerate(mouth_heights):
            mouth_surf = pygame.Surface((300, 150), pygame.SRCALPHA)
            width = 180
            x = (300 - width) // 2
            y = (150 - height) // 2
            
            # Draw oval mouth
            mouth_rect = pygame.Rect(x, y, width, height)
            pygame.draw.ellipse(mouth_surf, (120, 112, 182), mouth_rect)
            pygame.draw.ellipse(mouth_surf, (0, 0, 0), mouth_rect, 3)
            
            self.mouth_images.append(mouth_surf)
        
        print(f"Created {len(self.mouth_images)} mouth positions")
        
        # Create placeholder eyes
        self.eyes = pygame.Surface((400, 200), pygame.SRCALPHA)
        # Left eye
        pygame.draw.circle(self.eyes, (255, 255, 255), (100, 100), 60)
        pygame.draw.circle(self.eyes, (0, 0, 0), (100, 100), 50, 3)
        pygame.draw.circle(self.eyes, (0, 0, 0), (100, 100), 25)
        pygame.draw.circle(self.eyes, (255, 255, 255), (90, 85), 8)
        
        # Right eye
        pygame.draw.circle(self.eyes, (255, 255, 255), (300, 100), 60)
        pygame.draw.circle(self.eyes, (0, 0, 0), (300, 100), 50, 3)
        pygame.draw.circle(self.eyes, (0, 0, 0), (300, 100), 25)
        pygame.draw.circle(self.eyes, (255, 255, 255), (290, 85), 8)
        
        # Create placeholder cheeks
        self.cheeks = pygame.Surface((500, 250), pygame.SRCALPHA)
        pygame.draw.circle(self.cheeks, (255, 56, 60, 127), (125, 125), 50)
        pygame.draw.circle(self.cheeks, (255, 56, 60, 127), (375, 125), 50)
        
        # No glasses for now
        self.glasses = None
        
        print("Asset loading completed (using generated graphics)")

    def start_audio_input_stream(self):
        """Start the audio input stream for listening"""
        if not self.audio:
            print("Audio not available - skipping audio input stream")
            return
            
        try:
            # Use 16-bit integer format which is widely supported by devices and
            # compatible with many speech-to-text systems.
            self.input_stream = self.audio.open(
                format=pyaudio.paInt16,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                frames_per_buffer=self.chunk,
                stream_callback=self.audio_input_callback
            )
            self.input_stream.start_stream()
            self.is_listening = True
            print("Audio input stream started")
        except Exception as e:
            print(f"Error starting audio input stream: {e}")
            self.is_listening = False

    def audio_input_callback(self, in_data, frame_count, time_info, status):
        """Audio input callback to process amplitude and record audio"""
        try:
            # Convert raw bytes to int16 numpy array (matches paInt16 format)
            audio_data = np.frombuffer(in_data, dtype=np.int16)

            # Normalize to [-1.0, 1.0] float range for RMS calculation
            audio_float = audio_data.astype(np.float32) / 32768.0

            # Calculate RMS amplitude for mouth sync
            amplitude = np.sqrt(np.mean(audio_float**2))

            # Zero-out very small values to avoid flicker
            if amplitude < 0.005:
                amplitude = 0.0
            
            # Update amplitude for mouth animation (only when not speaking)
            if not self.is_speaking:
                if amplitude > self.max_amplitude:
                    self.max_amplitude = amplitude * 1.1
                
                self.current_amplitude = amplitude
                if self.max_amplitude > 0:
                    self.normalized_amplitude = min(self.current_amplitude / self.max_amplitude, 1.0)
                else:
                    self.normalized_amplitude = 0.0
            
            # Record audio if we're actively listening
            if self.recording:
                self.recorded_frames.append(in_data)
                
        except Exception as e:
            print(f"Audio input callback error: {e}")
        
        return (in_data, pyaudio.paContinue)

    def check_for_wake_word(self, text):
        """Check if the text contains a wake word"""
        text_lower = text.lower()
        for wake_word in self.wake_words:
            if wake_word in text_lower:
                return True
        return False

    def start_recording(self):
        """Start recording audio for STT"""
        if not self.is_listening:
            self.status_message = "Audio not available"
            return
            
        self.recorded_frames = []
        self.recording = True
        self.status_message = "Listening..."
        print("Started recording")

    def stop_recording(self):
        """Stop recording and process the audio"""
        if not self.recording:
            return
        
        self.recording = False
        self.status_message = "Processing speech..."
        
        if not self.recorded_frames:
            self.status_message = "No audio recorded"
            return
        
        # Process the recorded audio in a separate thread
        threading.Thread(target=self.process_recorded_audio, daemon=True).start()

    def process_recorded_audio(self):
        """Process recorded audio through STT service"""
        try:
            # Convert recorded frames to WAV file
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                temp_filename = temp_file.name
            
            # Create WAV file from recorded frames
            if self.audio:
                wf = wave.open(temp_filename, 'wb')
                wf.setnchannels(self.channels)
                # Use sample width matching the input stream (paInt16)
                wf.setsampwidth(self.audio.get_sample_size(pyaudio.paInt16))
                wf.setframerate(self.sample_rate)
                wf.writeframes(b''.join(self.recorded_frames))
                wf.close()
            else:
                self.status_message = "Audio not available"
                return
            
            # Send to STT service
            try:
                with open(temp_filename, 'rb') as audio_file:
                    files = {'file': ('audio.wav', audio_file, 'audio/wav')}
                    response = requests.post(f"{self.stt_url}/transcribe", files=files, timeout=10)
            except requests.exceptions.RequestException as e:
                print(f"STT service connection error: {e}")
                self.status_message = "STT service unavailable"
                return
            finally:
                # Clean up temp file
                if os.path.exists(temp_filename):
                    os.unlink(temp_filename)
            
            if response.status_code == 200:
                result = response.json()
                if result.get('success'):
                    text = result.get('text', '').strip()
                    print(f"STT Result: {text}")
                    
                    if text:
                        self.last_user_input = text
                        
                        # Check for wake word if we're in wake word mode
                        
                        self.listening_for_wake_word = False
                              
                       
                            # Process the user's question
                        self.process_user_input(text)
                    else:
                        self.status_message = "I didn't catch that. Please try again."
                else:
                    error_msg = result.get('error', 'Speech recognition failed')
                    print(f"STT Error: {error_msg}")
                    self.status_message = "Sorry, I couldn't understand that."
            else:
                print(f"STT Service error: {response.status_code}")
                self.status_message = "Speech recognition service unavailable."
                
        except Exception as e:
            print(f"Error processing recorded audio: {e}")
            self.status_message = "Error processing speech."

    def process_user_input(self, user_text):
        """Process user input through LLM and generate response"""
        self.status_message = "Thinking..."
        self.is_processing = True
        
        # Process in separate thread to keep UI responsive
        threading.Thread(target=self._process_llm_request, args=(user_text,), daemon=True).start()

    def _process_llm_request(self, user_text):
        """Send request to LLM service and get response"""
        try:
            # Prepare conversation history
            history = self.conversation_history[-5:] if self.conversation_history else []
            
            payload = {
                "message": user_text,
                "conversation_history": history,
                "temperature": 0.7
            }
            
            response = requests.post(
                f"{self.llm_url}/chat",
                json=payload,
                timeout=20
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get('success'):
                    ai_response = result.get('response', '')
                    print(f"KAIRA Response: {ai_response}")
                    
                    # Add to conversation history
                    self.conversation_history.append({"role": "user", "content": user_text})
                    self.conversation_history.append({"role": "assistant", "content": ai_response})
                    
                    # Keep only last 10 exchanges
                    if len(self.conversation_history) > 20:
                        self.conversation_history = self.conversation_history[-20:]
                    
                    self.current_response = ai_response
                    self.status_message = "Speaking..."
                    
                    # Speak the response
                    self.speak_text(ai_response)
                else:
                    self.status_message = "Sorry, I had trouble generating a response."
                    self.speak_text("Sorry, I had trouble generating a response.")
            else:
                print(f"LLM Service error: {response.status_code}")
                self.status_message = "AI service unavailable."
                self.speak_text("I'm having technical difficulties. Please try again.")
                
        except requests.exceptions.RequestException as e:
            print(f"LLM service connection error: {e}")
            self.status_message = "AI service unavailable."
            self.speak_text("I'm having technical difficulties. Please try again.")
        except Exception as e:
            print(f"Error processing LLM request: {e}")
            self.status_message = "Error generating response."
            self.speak_text("I'm sorry, I encountered an error.")
        finally:
            self.is_processing = False

    def speak_text(self, text):
        """Send text to TTS service and play the audio"""
        try:
            self.is_speaking = True
            
            # Send to TTS service
            payload = {"text": text}
            response = requests.post(
                f"{self.tts_url}/synthesize_realtime",
                json=payload,
                timeout=20
            )
            
            if response.status_code == 200:
                # Save audio to temporary file
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                    temp_filename = temp_file.name
                    temp_file.write(response.content)
                
                # Play audio and sync mouth movements
                self.play_audio_with_sync(temp_filename)
                
                # Clean up
                if os.path.exists(temp_filename):
                    os.unlink(temp_filename)
            else:
                print(f"TTS Service error: {response.status_code}")
                
        except requests.exceptions.RequestException as e:
            print(f"TTS service connection error: {e}")
        except Exception as e:
            print(f"Error in speak_text: {e}")
        finally:
            self.is_speaking = False
            self.status_message = "Say 'KAIRA' to wake me up..." if self.listening_for_wake_word else "Listening for your question..."

    def play_audio_with_sync(self, audio_filename):
        """Play audio file while syncing mouth movements"""
        try:
            # Load and play audio
            pygame.mixer.music.load(audio_filename)
            pygame.mixer.music.play()
            
            # Simulate mouth sync by cycling through mouth positions
            start_time = time.time()
            
            while pygame.mixer.music.get_busy():
                # Cycle through mouth positions to simulate speaking
                current_time = time.time() - start_time
                
                # Change mouth position every 0.1 seconds
                mouth_index = int((current_time * 10) % len(self.mouth_images))
                self.current_mouth_index = mouth_index
                
                time.sleep(0.05)  # Small delay
                
            # Return to closed mouth
            self.current_mouth_index = 0
            
        except Exception as e:
            print(f"Error playing audio: {e}")

    def update_mouth_position(self):
        """Update mouth position based on normalized amplitude"""
        if self.is_speaking:
            # Mouth positions are handled by play_audio_with_sync during speaking
            return
            
        for i, (min_thresh, max_thresh) in enumerate(self.mouth_thresholds):
            if min_thresh <= self.normalized_amplitude < max_thresh:
                self.current_mouth_index = i
                break
        else:
            # If amplitude is 1.0 or above, use the last mouth position
            self.current_mouth_index = len(self.mouth_images) - 1

    def draw_face(self):
        """Draw the complete KAIRA face and UI"""
        # Clear screen with background
        self.screen.blit(self.background, (0, 0))
        
        # Calculate positions (centered in right side of screen)
        face_center_x = self.screen_width - 400
        face_center_y = self.screen_height // 2
        
        # Draw cheeks/blush (behind other elements)
        if self.cheeks:
            cheek_rect = self.cheeks.get_rect()
            cheek_rect.center = (face_center_x, face_center_y - 30)
            self.screen.blit(self.cheeks, cheek_rect)
        
        # Draw eyes
        if self.eyes:
            eye_rect = self.eyes.get_rect()
            eye_rect.center = (face_center_x, face_center_y - 100)
            self.screen.blit(self.eyes, eye_rect)
        
        # Draw glasses if available
        if self.glasses:
            glasses_rect = self.glasses.get_rect()
            glasses_rect.center = (face_center_x, face_center_y - 100)
            self.screen.blit(self.glasses, glasses_rect)
        
        # Draw mouth based on current amplitude or speaking state
        if 0 <= self.current_mouth_index < len(self.mouth_images):
            mouth_img = self.mouth_images[self.current_mouth_index]
            mouth_rect = mouth_img.get_rect()
            mouth_rect.center = (face_center_x, face_center_y + 80)
            self.screen.blit(mouth_img, mouth_rect)
        
        # Draw UI elements on the left side
        self.draw_ui()
        
        # Draw status indicators
        self.draw_status_indicators()

    def draw_ui(self):
        """Draw the user interface elements"""
        # UI Panel background
        ui_panel = pygame.Surface((500, self.screen_height - 100), pygame.SRCALPHA)
        ui_panel.fill((0, 0, 0, 100))
        self.screen.blit(ui_panel, (50, 50))
        
        y_offset = 80
        
        # KAIRA Title
        title_text = self.font_large.render("KAIRA", True, (255, 255, 255))
        self.screen.blit(title_text, (70, y_offset))
        y_offset += 60
        
        # Subtitle
        subtitle_text = self.font_small.render("Knowledge-based Articulated Intelligent", True, (200, 200, 200))
        self.screen.blit(subtitle_text, (70, y_offset))
        y_offset += 25
        subtitle_text2 = self.font_small.render("Robotic Assistant", True, (200, 200, 200))
        self.screen.blit(subtitle_text2, (70, y_offset))
        y_offset += 50
        
        # Status
        status_text = self.font_medium.render("Status:", True, (255, 255, 255))
        self.screen.blit(status_text, (70, y_offset))
        y_offset += 35
        
        # Wrap long status messages
        status_lines = self.wrap_text(self.status_message, self.font_small, 400)
        for line in status_lines:
            status_msg = self.font_small.render(line, True, (150, 255, 150))
            self.screen.blit(status_msg, (70, y_offset))
            y_offset += 25
        
        y_offset += 20
        
        # Last user input
        if self.last_user_input:
            user_text = self.font_medium.render("You said:", True, (255, 255, 255))
            self.screen.blit(user_text, (70, y_offset))
            y_offset += 35
            
            # Wrap user input
            input_lines = self.wrap_text(f'"{self.last_user_input}"', self.font_small, 400)
            for line in input_lines:
                input_msg = self.font_small.render(line, True, (255, 255, 150))
                self.screen.blit(input_msg, (70, y_offset))
                y_offset += 25
        
        y_offset += 20
        
        # Current response
        if self.current_response and not self.listening_for_wake_word:
            response_text = self.font_medium.render("KAIRA says:", True, (255, 255, 255))
            self.screen.blit(response_text, (70, y_offset))
            y_offset += 35
            
            # Wrap response
            response_lines = self.wrap_text(f'"{self.current_response}"', self.font_small, 400)
            for line in response_lines:
                resp_msg = self.font_small.render(line, True, (150, 200, 255))
                self.screen.blit(resp_msg, (70, y_offset))
                y_offset += 25
        
        # Instructions at bottom
        y_bottom = self.screen_height - 150
        
        instructions = [
            "Controls:",
            "SPACE - Start/Stop recording",
            "R - Reset (return to wake word mode)",
            "D - Toggle debug info",
            "T - Test TTS",
            "Q - Test question",
            "ESC - Exit"
        ]
        
        for instruction in instructions:
            color = (255, 255, 255) if instruction == "Controls:" else (180, 180, 180)
            inst_text = self.font_small.render(instruction, True, color)
            self.screen.blit(inst_text, (70, y_bottom))
            y_bottom += 22

    def draw_status_indicators(self):
        """Draw visual status indicators"""
        # Recording indicator
        if self.recording:
            pygame.draw.circle(self.screen, (255, 0, 0), (self.screen_width - 50, 50), 15)
            rec_text = self.font_small.render("REC", True, (255, 255, 255))
            self.screen.blit(rec_text, (self.screen_width - 80, 70))
        
        # Processing indicator
        if self.is_processing:
            pygame.draw.circle(self.screen, (255, 255, 0), (self.screen_width - 50, 100), 15)
            proc_text = self.font_small.render("THINKING", True, (255, 255, 255))
            self.screen.blit(proc_text, (self.screen_width - 120, 120))
        
        # Speaking indicator
        if self.is_speaking:
            pygame.draw.circle(self.screen, (0, 255, 0), (self.screen_width - 50, 150), 15)
            speak_text = self.font_small.render("SPEAKING", True, (255, 255, 255))
            self.screen.blit(speak_text, (self.screen_width - 120, 170))
        
        # Debug info
        if self.show_debug:
            debug_y = self.screen_height - 100
            
            # Amplitude indicator
            pygame.draw.rect(self.screen, (255, 255, 255), (self.screen_width - 250, debug_y, 200, 20), 2)
            amplitude_width = int(self.normalized_amplitude * 200)
            if amplitude_width > 0:
                color = (0, 255, 0) if not self.is_speaking else (0, 100, 255)
                pygame.draw.rect(self.screen, color, (self.screen_width - 250, debug_y, amplitude_width, 20))
            
            # Debug text
            debug_text = self.font_small.render(f"Amplitude: {self.normalized_amplitude:.2f} | Mouth: {self.current_mouth_index}", True, (255, 255, 255))
            self.screen.blit(debug_text, (self.screen_width - 250, debug_y + 25))
            
            # Audio status
            audio_status = "Audio: ON" if self.is_listening else "Audio: OFF"
            audio_text = self.font_small.render(audio_status, True, (200, 200, 200))
            self.screen.blit(audio_text, (self.screen_width - 250, debug_y + 45))

    def wrap_text(self, text, font, max_width):
        """Wrap text to fit within max_width"""
        words = text.split(' ')
        lines = []
        current_line = ""
        
        for word in words:
            test_line = current_line + (" " if current_line else "") + word
            try:
                if font.size(test_line)[0] <= max_width:
                    current_line = test_line
                else:
                    if current_line:
                        lines.append(current_line)
                    current_line = word
            except:
                # Fallback if font sizing fails
                if len(test_line) * 8 <= max_width:  # Rough character width estimate
                    current_line = test_line
                else:
                    if current_line:
                        lines.append(current_line)
                    current_line = word
        
        if current_line:
            lines.append(current_line)
        
        return lines

    def check_services(self):
        """Check if all services are running"""
        services = {
            "STT": self.stt_url,
            "TTS": self.tts_url,
            "LLM": self.llm_url
        }
        
        for service_name, url in services.items():
            try:
                response = requests.get(f"{url}/health", timeout=20)
                if response.status_code == 200:
                    print(f"SUCCESS: {service_name} service is running")
                else:
                    print(f"ERROR: {service_name} service returned status {response.status_code}")
            except Exception as e:
                print(f"ERROR: {service_name} service is not available: {e}")

    def run(self):
        """Main application loop"""
        print("Starting KAIRA...")
        
        # Check services
        self.check_services()
        
        # Start audio input stream
        self.start_audio_input_stream()
        
        print("KAIRA is ready!")
        if self.is_listening:
            print("Say 'KAIRA' to wake me up, or use SPACE to manually record.")
        else:
            print("Audio not available - use SPACE for manual recording mode.")
        
        running = True
        
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_SPACE:
                        # Toggle recording
                        if self.recording:
                            self.stop_recording()
                        else:
                            self.start_recording()
                    elif event.key == pygame.K_r:
                        # Reset to wake word mode
                        self.listening_for_wake_word = True
                        self.current_response = ""
                        self.last_user_input = ""
                        self.conversation_history = []
                        self.status_message = "Say 'KAIRA' to wake me up..."
                        print("Reset to wake word mode")
                    elif event.key == pygame.K_d:
                        # Toggle debug info
                        self.show_debug = not self.show_debug
                        print(f"Debug info: {'ON' if self.show_debug else 'OFF'}")
                    elif event.key == pygame.K_t:
                        # Test TTS
                        self.speak_text("This is a test of the text to speech system.")
                    elif event.key == pygame.K_q:
                        # Quick test question
                        self.process_user_input("What is KAIRA?")
            
            # Update mouth position based on current amplitude
            self.update_mouth_position()
            
            # Draw everything
            self.draw_face()
            
            # Update display
            pygame.display.flip()
            self.clock.tick(60)  # 60 FPS
        
        self.cleanup()

    def cleanup(self):
        """Clean up resources"""
        print("Cleaning up...")
        
        if self.input_stream:
            try:
                self.input_stream.stop_stream()
                self.input_stream.close()
            except:
                pass
        
        if self.audio:
            try:
                self.audio.terminate()
            except:
                pass
        
        try:
            pygame.mixer.quit()
            pygame.quit()
        except:
            pass
        
        print("Cleanup complete")


def main():
    """Main function to run KAIRA face application"""
    print("KAIRA - Knowledge-based Articulated Intelligent Robotic Assistant")
    print("=" * 70)
    
    # Create assets folder structure
    assets_folder = "assets"
    os.makedirs(assets_folder, exist_ok=True)
    
    print("Instructions:")
    print("1. Make sure services are running on ports 8001, 8004, 8003")
    print("2. Controls:")
    print("   - SPACE: Start/Stop recording")
    print("   - R: Reset to wake word mode")
    print("   - D: Toggle debug info")
    print("   - T: Test TTS")
    print("   - Q: Test question")
    print("   - ESC: Exit")
    print("=" * 70)
    
    try:
        kaira = KAIRAFace(assets_folder)
        kaira.run()
    except KeyboardInterrupt:
        print("\nKAIRA shutting down...")
    except Exception as e:
        print(f"ERROR: Error running KAIRA: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()