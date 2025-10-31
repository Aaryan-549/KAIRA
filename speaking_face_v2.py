"""
KAIRA Speaking Face v2.0 - Optimized for unified service
- WebSocket streaming for real-time responses
- Async audio playback
- Better performance and user experience
"""

import pygame
import pyaudio
import wave
import numpy as np
import asyncio
import json
import tempfile
import os
from pathlib import Path
import time

# For HTTP fallback
import requests

# For WebSocket
try:
    import websockets
    WEBSOCKET_AVAILABLE = True
except ImportError:
    WEBSOCKET_AVAILABLE = False
    print("⚠️  websockets not installed. Install with: pip install websockets")

class OptimizedKAIRAFace:
    def __init__(self, use_websocket=True):
        # Initialize pygame
        pygame.init()
        pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
        
        # Display settings - can be fullscreen or windowed
        self.fullscreen = False
        if self.fullscreen:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode((1280, 720))
        
        self.screen_width, self.screen_height = self.screen.get_size()
        pygame.display.set_caption("KAIRA v2.0")
        
        # Colors - Modern minimalist design
        self.BLACK = (0, 0, 0)
        self.CYAN = (0, 208, 255)
        self.WHITE = (255, 255, 255)
        self.RED = (255, 50, 50)
        self.GRAY = (100, 100, 100)
        
        # Face parameters
        self.eye_width = 120
        self.eye_height = 40
        self.mouth_width = 200
        self.mouth_openness = 0  # 0 to 1
        self.target_mouth_openness = 0
        
        # Blinking
        self.blink_timer = 0
        self.is_blinking = False
        
        # Audio system
        try:
            self.audio = pyaudio.PyAudio()
            self.audio_available = True
        except Exception as e:
            print(f"⚠️  PyAudio not available: {e}")
            self.audio_available = False
        
        # Recording
        self.is_recording = False
        self.recording_frames = []
        self.input_stream = None
        
        # Status
        self.status_text = "Press SPACE to talk"
        self.transcript_text = ""
        self.response_text = ""
        self.is_speaking = False
        self.is_processing = False
        
        # Service URLs
        self.use_websocket = use_websocket and WEBSOCKET_AVAILABLE
        self.service_url = "http://localhost:8000"
        self.ws_url = "ws://localhost:8000/talk_stream"
        
        # Performance tracking
        self.last_response_time = 0
        
        # Animation
        self.clock = pygame.time.Clock()
        self.running = True
        
        # Check service availability
        self.check_service()
    
    def check_service(self):
        """Check if KAIRA unified service is running"""
        try:
            response = requests.get(f"{self.service_url}/health", timeout=2)
            if response.status_code == 200:
                data = response.json()
                print("✅ KAIRA service connected")
                print(f"   LLM: {data.get('llm_type', 'unknown')}")
                print(f"   Models: {data.get('models_loaded', {})}")
            else:
                print("⚠️  KAIRA service responded with status:", response.status_code)
        except Exception as e:
            print(f"⚠️  KAIRA service not available: {e}")
            print("   Start it with: python kaira_unified.py")
    
    def draw_face(self):
        """Draw minimalist robot face with smooth animations"""
        self.screen.fill(self.BLACK)
        
        center_x = self.screen_width // 2
        center_y = self.screen_height // 2
        
        # Eyes
        left_eye_x = center_x - 180
        right_eye_x = center_x + 60
        eye_y = center_y - 80
        
        if not self.is_blinking:
            # Left eye
            pygame.draw.rect(
                self.screen, self.CYAN,
                (left_eye_x, eye_y, self.eye_width, self.eye_height),
                0, 10
            )
            # Right eye
            pygame.draw.rect(
                self.screen, self.CYAN,
                (right_eye_x, eye_y, self.eye_width, self.eye_height),
                0, 10
            )
        else:
            # Blinking (horizontal lines)
            pygame.draw.line(
                self.screen, self.CYAN,
                (left_eye_x, eye_y + self.eye_height // 2),
                (left_eye_x + self.eye_width, eye_y + self.eye_height // 2),
                3
            )
            pygame.draw.line(
                self.screen, self.CYAN,
                (right_eye_x, eye_y + self.eye_height // 2),
                (right_eye_x + self.eye_width, eye_y + self.eye_height // 2),
                3
            )
        
        # Mouth - animated based on speaking
        mouth_x = center_x - self.mouth_width // 2
        mouth_y = center_y + 80
        mouth_height = int(20 + (60 * self.mouth_openness))
        
        pygame.draw.rect(
            self.screen, self.CYAN,
            (mouth_x, mouth_y, self.mouth_width, mouth_height),
            0, 15
        )
        
        # Status indicator (top center)
        font_small = pygame.font.Font(None, 32)
        status_surface = font_small.render(self.status_text, True, self.CYAN)
        status_rect = status_surface.get_rect(center=(center_x, 50))
        self.screen.blit(status_surface, status_rect)
        
        # Transcript (user said)
        if self.transcript_text:
            font_transcript = pygame.font.Font(None, 28)
            transcript_label = font_transcript.render("You:", True, self.GRAY)
            transcript_content = font_transcript.render(
                self.transcript_text[:80] + ("..." if len(self.transcript_text) > 80 else ""),
                True, self.WHITE
            )
            self.screen.blit(transcript_label, (50, 100))
            self.screen.blit(transcript_content, (120, 100))
        
        # Response (KAIRA says) - streaming
        if self.response_text:
            font_response = pygame.font.Font(None, 28)
            response_label = font_response.render("KAIRA:", True, self.CYAN)
            
            # Word wrap response text
            words = self.response_text.split()
            lines = []
            current_line = ""
            
            for word in words:
                test_line = current_line + word + " "
                if font_response.size(test_line)[0] < self.screen_width - 200:
                    current_line = test_line
                else:
                    if current_line:
                        lines.append(current_line)
                    current_line = word + " "
            
            if current_line:
                lines.append(current_line)
            
            self.screen.blit(response_label, (50, 150))
            
            y_offset = 150
            for i, line in enumerate(lines[:4]):  # Show max 4 lines
                line_surface = font_response.render(line, True, self.WHITE)
                self.screen.blit(line_surface, (140, y_offset + (i * 30)))
        
        # Recording indicator (bottom right)
        if self.is_recording:
            pygame.draw.circle(self.screen, self.RED, 
                             (self.screen_width - 50, self.screen_height - 50), 15)
            pulse = int(10 + 5 * np.sin(time.time() * 10))
            pygame.draw.circle(self.screen, self.RED, 
                             (self.screen_width - 50, self.screen_height - 50), 
                             15 + pulse, 2)
        
        # Processing indicator (thinking animation)
        if self.is_processing:
            dots = "." * (int(time.time() * 2) % 4)
            thinking_text = f"Thinking{dots}"
            thinking_surface = font_small.render(thinking_text, True, self.CYAN)
            self.screen.blit(thinking_surface, (self.screen_width - 200, self.screen_height - 50))
        
        # Performance metrics (bottom left)
        if self.last_response_time > 0:
            font_perf = pygame.font.Font(None, 24)
            perf_text = f"Response: {self.last_response_time:.2f}s"
            perf_surface = font_perf.render(perf_text, True, self.GRAY)
            self.screen.blit(perf_surface, (20, self.screen_height - 40))
        
        pygame.display.flip()
    
    def update_animations(self, dt):
        """Update smooth animations"""
        # Smooth mouth animation
        if self.mouth_openness != self.target_mouth_openness:
            diff = self.target_mouth_openness - self.mouth_openness
            self.mouth_openness += diff * 10 * dt  # Smooth interpolation
        
        # Blinking logic
        self.blink_timer += 1
        if self.blink_timer > 180:  # ~3 seconds at 60 FPS
            self.is_blinking = True
            if self.blink_timer > 185:  # Blink duration
                self.is_blinking = False
                self.blink_timer = 0
    
    async def record_audio(self):
        """Record audio asynchronously"""
        if not self.audio_available:
            self.status_text = "Audio not available"
            return None
        
        self.is_recording = True
        self.recording_frames = []
        self.status_text = "🎤 Listening..."
        
        try:
            self.input_stream = self.audio.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=16000,
                input=True,
                frames_per_buffer=1024
            )
            
            while self.is_recording:
                data = self.input_stream.read(1024, exception_on_overflow=False)
                self.recording_frames.append(data)
                await asyncio.sleep(0.01)
            
            self.input_stream.stop_stream()
            self.input_stream.close()
            
            # Save to WAV file
            temp_file = tempfile.mktemp(suffix=".wav")
            wf = wave.open(temp_file, "wb")
            wf.setnchannels(1)
            wf.setsampwidth(self.audio.get_sample_size(pyaudio.paInt16))
            wf.setframerate(16000)
            wf.writeframes(b''.join(self.recording_frames))
            wf.close()
            
            return temp_file
        
        except Exception as e:
            print(f"Recording error: {e}")
            self.status_text = f"Error: {e}"
            return None
    
    async def process_with_websocket(self, audio_file):
        """Process using WebSocket for streaming responses"""
        self.is_processing = True
        self.status_text = "🤔 Processing..."
        self.response_text = ""
        start_time = time.time()
        
        try:
            # Read audio file
            with open(audio_file, "rb") as f:
                audio_data = f.read()
            
            # Connect to WebSocket
            async with websockets.connect(self.ws_url) as websocket:
                # Send audio
                await websocket.send(audio_data)
                
                # Receive streaming responses
                full_response = ""
                
                while True:
                    try:
                        message = await websocket.recv()
                        
                        if isinstance(message, bytes):
                            # Received audio - play it
                            self.last_response_time = time.time() - start_time
                            await self.play_response_audio(message)
                            break
                        else:
                            # JSON message
                            data = json.loads(message)
                            
                            if data["type"] == "transcript":
                                self.transcript_text = data['text']
                                self.status_text = "✓ Heard you!"
                            
                            elif data["type"] == "response_chunk":
                                full_response += data["text"]
                                self.response_text = full_response
                                # Update display immediately for real-time effect
                                self.draw_face()
                            
                            elif data["type"] == "error":
                                self.status_text = f"Error: {data['message']}"
                                break
                    
                    except websockets.exceptions.ConnectionClosed:
                        break
        
        except Exception as e:
            self.status_text = f"Error: {str(e)}"
            print(f"WebSocket error: {e}")
        
        finally:
            self.is_processing = False
            self.status_text = "Press SPACE to talk"
    
    async def process_with_http(self, audio_file):
        """Fallback: Process using HTTP endpoint"""
        self.is_processing = True
        self.status_text = "🤔 Processing..."
        start_time = time.time()
        
        try:
            with open(audio_file, "rb") as f:
                files = {'audio': (os.path.basename(audio_file), f, 'audio/wav')}
                response = requests.post(
                    f"{self.service_url}/talk",
                    files=files,
                    timeout=30
                )
            
            if response.status_code == 200:
                # Get metadata from headers
                self.transcript_text = response.headers.get('X-Transcript', '')
                self.response_text = response.headers.get('X-Response', '')
                self.last_response_time = float(response.headers.get('X-Processing-Time', 0))
                
                # Save and play audio
                temp_response = tempfile.mktemp(suffix=".wav")
                with open(temp_response, "wb") as f:
                    f.write(response.content)
                
                await self.play_response_audio_file(temp_response)
                os.remove(temp_response)
            else:
                self.status_text = f"Error: {response.status_code}"
        
        except Exception as e:
            self.status_text = f"Error: {str(e)}"
            print(f"HTTP error: {e}")
        
        finally:
            self.is_processing = False
            self.status_text = "Press SPACE to talk"
    
    async def play_response_audio(self, audio_data):
        """Play audio from bytes with mouth animation"""
        self.is_speaking = True
        
        # Save to temp file
        temp_file = tempfile.mktemp(suffix=".wav")
        with open(temp_file, "wb") as f:
            f.write(audio_data)
        
        await self.play_response_audio_file(temp_file)
        
        os.remove(temp_file)
        self.is_speaking = False
    
    async def play_response_audio_file(self, audio_file):
        """Play audio file with mouth sync"""
        try:
            # Load audio file
            pygame.mixer.music.load(audio_file)
            
            # Also read for amplitude analysis
            wf = wave.open(audio_file, "rb")
            audio_array = np.frombuffer(
                wf.readframes(wf.getnframes()),
                dtype=np.int16
            )
            wf.close()
            
            # Play audio
            pygame.mixer.music.play()
            
            # Animate mouth based on amplitude
            frame_duration = 0.05  # 50ms frames
            sample_rate = 22050
            samples_per_frame = int(sample_rate * frame_duration)
            
            frame_index = 0
            total_frames = len(audio_array) // samples_per_frame
            
            while pygame.mixer.music.get_busy() and frame_index < total_frames:
                start_sample = frame_index * samples_per_frame
                end_sample = min(start_sample + samples_per_frame, len(audio_array))
                frame_audio = audio_array[start_sample:end_sample]
                
                if len(frame_audio) > 0:
                    # Calculate amplitude
                    rms = np.sqrt(np.mean(frame_audio.astype(np.float32) ** 2))
                    normalized = min(rms / 3000.0, 1.0)
                    self.target_mouth_openness = normalized
                else:
                    self.target_mouth_openness = 0
                
                self.update_animations(frame_duration)
                self.draw_face()
                
                frame_index += 1
                await asyncio.sleep(frame_duration)
            
            self.target_mouth_openness = 0
        
        except Exception as e:
            print(f"Audio playback error: {e}")
    
    async def handle_space_press(self):
        """Handle space bar press for recording toggle"""
        if self.is_recording:
            # Stop recording
            self.is_recording = False
            
            # Wait for recording to finish
            await asyncio.sleep(0.1)
            
            # Get the recorded file
            audio_file = await self.record_audio()
            
            if audio_file:
                # Process the audio
                if self.use_websocket:
                    await self.process_with_websocket(audio_file)
                else:
                    await self.process_with_http(audio_file)
                
                # Cleanup
                if os.path.exists(audio_file):
                    os.remove(audio_file)
        else:
            # Start recording
            recording_task = asyncio.create_task(self.record_audio())
    
    async def run(self):
        """Main async loop"""
        print("\n" + "="*70)
        print("🤖 KAIRA v2.0 - Optimized Speaking Face")
        print("="*70)
        print("\n🎮 Controls:")
        print("  SPACE  → Start/Stop Recording")
        print("  ESC    → Exit")
        print("  F      → Toggle Fullscreen")
        print("\n✨ Features:")
        print(f"  • WebSocket Streaming: {'✓' if self.use_websocket else '✗ (fallback to HTTP)'}")
        print(f"  • Real-time Response Display")
        print(f"  • Mouth Sync Animation")
        print(f"  • Performance Metrics")
        print("="*70 + "\n")
        
        recording_task = None
        
        while self.running:
            dt = self.clock.tick(60) / 1000.0  # Delta time in seconds
            
            # Handle events
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self.running = False
                    
                    elif event.key == pygame.K_f:
                        # Toggle fullscreen
                        self.fullscreen = not self.fullscreen
                        if self.fullscreen:
                            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                        else:
                            self.screen = pygame.display.set_mode((1280, 720))
                        self.screen_width, self.screen_height = self.screen.get_size()
                    
                    elif event.key == pygame.K_SPACE:
                        if not self.is_processing:
                            await self.handle_space_press()
            
            # Update and draw
            self.update_animations(dt)
            self.draw_face()
            
            await asyncio.sleep(0.001)  # Small sleep for async cooperation
        
        # Cleanup
        self.cleanup()
    
    def cleanup(self):
        """Clean up resources"""
        print("\n🧹 Cleaning up...")
        
        if self.input_stream:
            try:
                self.input_stream.stop_stream()
                self.input_stream.close()
            except:
                pass
        
        if self.audio_available:
            try:
                self.audio.terminate()
            except:
                pass
        
        try:
            pygame.mixer.quit()
            pygame.quit()
        except:
            pass
        
        print("✅ Cleanup complete - Goodbye!")

# =============================================================================
# RUN
# =============================================================================

def main():
    """Main function to run KAIRA face application"""
    try:
        # Check if WebSocket is available
        use_ws = WEBSOCKET_AVAILABLE
        
        face = OptimizedKAIRAFace(use_websocket=use_ws)
        asyncio.run(face.run())
    
    except KeyboardInterrupt:
        print("\n\n⚡ KAIRA interrupted - Shutting down gracefully...")
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
