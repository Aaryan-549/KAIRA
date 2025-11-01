from urllib import response
import pygame
import numpy as np
import pyaudio
import threading
import time
import os
import requests
import tempfile
from pathlib import Path
import wave
import math
import sounddevice as sd
import numpy as np
from google.cloud import texttospeech
import pyttsx3  # For audio playback
  # For audio playback

class KAIRAFace:
    def __init__(self):
        # Initialize pygame
        pygame.init()
        pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
        # Fullscreen setup
        self.engine = pyttsx3.init()
        self.client = texttospeech.TextToSpeechClient.from_service_account_file('C:\\Users\\User\\Desktop\\LLM\\KAIRA---Testing-Module\\service_key.json')
        self.screen = pygame.display.set_mode((1280,720))
        self.screen_width, self.screen_height = self.screen.get_size()
        pygame.display.set_caption("KAIRA")
        
        # Color scheme - Black and Cyan/Blue
        self.bg_color = (0, 0, 0)  # Black background
        self.accent_color = (0, 208, 255)  # Cyan/Blue accent (#00D0FF)
        self.accent_color_dim = (0, 150, 200)  # Dimmer cyan
        self.engine.connect('started-word', self.on_word)
        # Audio settings - CHANGED TO 16kHz for better STT compatibility
        self.chunk = 2048
        self.sample_rate = 16000  # Changed from 8000
        self.channels = 1
        
        # Amplitude tracking for mouth sync
        self.current_amplitude = 0.0
        self.max_amplitude = 0.1
        self.normalized_amplitude = 0.0
        self.is_speaking = False
        self.is_listening = False
        self.p = pyaudio.PyAudio()
        self.stream = self.p.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=24000,
            output=True
        )
        # Audio stream
        self.audio = None
        self.input_stream = None
        
        # Service URLs
        self.stt_url = "http://localhost:8001"
        self.tts_url = "http://localhost:8004" 
        self.llm_url = "http://localhost:8003"
        
        # Initialize audio
        self.init_audio()
        
        # Expression state
        self.current_expression = "neutral"
        self.target_mouth_scale = 1.0
        self.current_mouth_scale = 1.0
        
        # Waveform for speaking
        self.waveform_amplitudes = [0.0] * 50  # 50 bars for waveform
        self.current_audio_amplitude = 0.0
        
        # Blinking
        self.is_blinking = False
        self.blink_scale = 1.0
        self.last_blink_time = time.time()
        
        # Conversation state
        self.conversation_history = []
        self.is_processing = False
        self.listening_for_wake_word = True
        self.wake_words = ["kaira", "kara", "cara", "kyra"]
        
        # Audio recording
        self.recording = False
        self.recorded_frames = []
        
        # 3D Mic/Thinking Animation
        self.animation_time = 0.0
        self.mic_particles = []  # For Perplexity-style pulse effect
        
        # Clock
        self.clock = pygame.time.Clock()
        
        # Check services
        self.check_services()


    def init_audio(self):
        """Initialize audio with error handling"""
        try:
            self.audio = pyaudio.PyAudio()
            print("Audio system initialized successfully")
        except Exception as e:
            print(f"Error initializing audio: {e}")
            self.audio = None

    def on_word(self, name, location, length):
        word = self.engine.utterance[location:location+length]
        print(f"Speaking: {word}", flush=True)

    def start_audio_input_stream(self):
        """Start the audio input stream for listening"""
        if not self.audio:
            print("Audio not available - skipping audio input stream")
            return
            
        try:
            # Changed to paInt16 for better compatibility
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
            # Changed to match paInt16 format
            audio_data = np.frombuffer(in_data, dtype=np.int16)
            # Normalize to [-1.0, 1.0]
            audio_float = audio_data.astype(np.float32) / 32768.0
            amplitude = np.sqrt(np.mean(audio_float**2))

            if amplitude < 0.005:  # Adjusted threshold
                amplitude = 0.0
            
            if not self.is_speaking:
                if amplitude > self.max_amplitude:
                    self.max_amplitude = amplitude * 1.1
                
                self.current_amplitude = amplitude
                if self.max_amplitude > 0:
                    self.normalized_amplitude = min(self.current_amplitude / self.max_amplitude, 1.0)
                else:
                    self.normalized_amplitude = 0.0
            
            if self.recording:
                self.recorded_frames.append(in_data)
                
        except Exception as e:
            print(f"Audio input callback error: {e}")
        
        return (in_data, pyaudio.paContinue)


    def start_recording(self):
        """Start recording audio for STT"""
        if not self.is_listening:
            print("Audio not available")
            return
            
        self.recorded_frames = []
        self.recording = True
        print("🎤 Started recording - Press SPACE again to stop")


    def stop_recording(self):
        """Stop recording and process the audio"""
        if not self.recording:
            return
        
        self.recording = False
        print("⏹️  Stopped recording - Processing...")
        
        if not self.recorded_frames:
            print("No audio recorded")
            return
        
        threading.Thread(target=self.process_recorded_audio, daemon=True).start()


    def process_recorded_audio(self):
        """Process recorded audio through STT service"""
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                temp_filename = temp_file.name
            
            if self.audio:
                wf = wave.open(temp_filename, 'wb')
                wf.setnchannels(self.channels)
                wf.setsampwidth(self.audio.get_sample_size(pyaudio.paInt16))  # Changed
                wf.setframerate(self.sample_rate)
                wf.writeframes(b''.join(self.recorded_frames))
                wf.close()
            else:
                return
            
            try:
                with open(temp_filename, 'rb') as audio_file:
                    files = {'file': ('audio.wav', audio_file, 'audio/wav')}
                    response = requests.post(f"{self.stt_url}/transcribe", files=files, timeout=10)
            except requests.exceptions.RequestException as e:
                print(f"STT service connection error: {e}")
                return
            finally:
                if os.path.exists(temp_filename):
                    os.unlink(temp_filename)
            
            if response.status_code == 200:
                result = response.json()
                if result.get('success'):
                    text = result.get('text', '').strip()
                    print(f"💬 You said: {text}")
                    
                    if text:
                        self.listening_for_wake_word = False
                        self.process_user_input(text)
                        
        except Exception as e:
            print(f"Error processing recorded audio: {e}")


    def process_user_input(self, user_text):
        """Process user input through LLM and generate response"""
        self.is_processing = True
        threading.Thread(target=self._process_llm_request, args=(user_text,), daemon=True).start()


    def speak_sentence(self,sentence):
        input_text = texttospeech.SynthesisInput(text=sentence)
        voice = texttospeech.VoiceSelectionParams(
            language_code="en-US",  # Change for other languages
            ssml_gender=texttospeech.SsmlVoiceGender.NEUTRAL
        )
        audio_config = texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.LINEAR16
        )

        response = self.client.synthesize_speech(
            input=input_text,
            voice=voice,
            audio_config=audio_config
        )

        # Play audio (response.audio_content is bytes)
        audio_np = np.frombuffer(response.audio_content, dtype=np.int16)
        sd.play(audio_np, samplerate=24000)
        sd.wait()


    def _process_llm_request(self, user_text):
        """Send request to LLM service and get response"""
        try:
            history = self.conversation_history[-5:] if self.conversation_history else []
            
            payload = {
                "message": user_text,
                "conversation_history": history,
                "temperature": 0.7
            }
            
            response = requests.post(
                f"{self.llm_url}/local",
                json=payload,
                timeout=20,
                stream=True  # Enable streaming
            )

            if response.status_code == 200:
                ai_response = ""  # Collect full response
                
                print(f"🤖 KAIRA: ", end="", flush=True)
                
                # Stream and display tokens in real-time
                sentence = ""
                ai_response = ""

                for chunk in response.iter_content(chunk_size=None, decode_unicode=True):
                    if chunk:
                        sentence += chunk
                        ai_response += chunk
                        self.engine.say(chunk)
                        self.engine.runAndWait()
                        
                        # Send complete sentence to TTS
                        if sentence[-1] == '.':
                            print(sentence, end="", flush=True)
                            sentence = ""

                # After stream ends, flush remaining audio
                print()

                # Update conversation history with complete response
                self.conversation_history.append({"role": "user", "content": user_text})
                self.conversation_history.append({"role": "assistant", "content": ai_response})
                
                if len(self.conversation_history) > 20:
                   self.conversation_history = self.conversation_history[-20:]
                
        except Exception as e:
            print(f"Error processing LLM request: {e}")
        finally:
            self.is_processing = False
                


    def speak_text(self, text):
        """Send text to TTS service and play the audio"""
        try:
            self.is_speaking = True
            self.current_expression = "happy"
            
            payload = {"text": text}
            response = requests.post(
                f"{self.tts_url}/synthesize_online_realtime_mp3",
                json=payload,
                timeout=20
            )
            
            if response.status_code == 200:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                    temp_filename = temp_file.name
                    temp_file.write(response.content)
                
                self.play_audio_with_sync(temp_filename)
                
                if os.path.exists(temp_filename):
                    os.unlink(temp_filename)
                    
        except Exception as e:
            print(f"Error in speak_text: {e}")
        finally:
            self.is_speaking = False
            self.current_expression = "neutral"


    def play_audio_with_sync(self, audio_filename):
        """Play audio file while syncing mouth movements"""
        try:
            wf = wave.open(audio_filename, 'rb')
            audio_data = wf.readframes(wf.getnframes())
            wf.close()
            
            audio_array = np.frombuffer(audio_data, dtype=np.int16)
            
            sample_rate = 22050
            frame_duration = 0.05
            samples_per_frame = int(sample_rate * frame_duration)
            
            pygame.mixer.music.load(audio_filename)
            pygame.mixer.music.play()
            
            frame_index = 0
            total_frames = len(audio_array) // samples_per_frame
            
            while pygame.mixer.music.get_busy() and frame_index < total_frames:
                start_sample = frame_index * samples_per_frame
                end_sample = min(start_sample + samples_per_frame, len(audio_array))
                frame_audio = audio_array[start_sample:end_sample]
                
                if len(frame_audio) > 0:
                    rms = np.sqrt(np.mean(frame_audio.astype(np.float32) ** 2))
                    normalized = min(rms / 3000.0, 1.0)
                    self.current_audio_amplitude = normalized
                    
                    self.waveform_amplitudes.pop(0)
                    self.waveform_amplitudes.append(normalized)
                else:
                    self.current_audio_amplitude = 0.0
                
                frame_index += 1
                time.sleep(frame_duration)
            
            self.current_audio_amplitude = 0.0
            self.waveform_amplitudes = [0.0] * 50
            
        except Exception as e:
            print(f"Error playing audio: {e}")


    def update_animations(self, dt):
        """Update smooth animations"""
        self.animation_time += dt
        
        # Smooth mouth scaling
        scale_speed = 5.0
        if self.is_speaking:
            self.current_mouth_scale += (self.target_mouth_scale - self.current_mouth_scale) * scale_speed * dt
        else:
            target = 1.0 + self.normalized_amplitude * 0.5
            self.current_mouth_scale += (target - self.current_mouth_scale) * scale_speed * dt
        
        # Auto-blink
        current_time = time.time()
        if current_time - self.last_blink_time > 3.0 + np.random.rand() * 2.0:
            self.trigger_blink()
            self.last_blink_time = current_time
        
        # Blink animation
        if self.is_blinking:
            self.blink_scale = max(0.05, self.blink_scale - 10.0 * dt)
            if self.blink_scale <= 0.05:
                self.blink_scale = 0.05
                threading.Timer(0.15, self.end_blink).start()
        else:
            self.blink_scale = min(1.0, self.blink_scale + 10.0 * dt)
        
        # Update mic particles for Perplexity-style animation
        if self.recording or self.is_processing:
            # Generate new particles periodically
            if len(self.mic_particles) < 3 and np.random.rand() < 0.1:
                self.mic_particles.append({
                    'radius': 20,
                    'alpha': 255,
                    'growth_rate': 60  # pixels per second
                })
            
            # Update existing particles
            for particle in self.mic_particles[:]:
                particle['radius'] += particle['growth_rate'] * dt
                particle['alpha'] = max(0, particle['alpha'] - 200 * dt)
                
                if particle['alpha'] <= 0:
                    self.mic_particles.remove(particle)
        else:
            self.mic_particles.clear()


    def trigger_blink(self):
        """Trigger a blink animation"""
        self.is_blinking = True


    def end_blink(self):
        """End the blink animation"""
        self.is_blinking = False


    def draw_3d_mic_animation(self):
        """Draw a 3D-style microphone/thinking animation in bottom right"""
        # Position in bottom right corner
        mic_x = self.screen_width - 120
        mic_y = self.screen_height - 120
        
        # Draw expanding pulse circles (Perplexity-style)
        for particle in self.mic_particles:
            alpha = int(particle['alpha'])
            color = (*self.accent_color, alpha)
            
            # Create surface with per-pixel alpha
            size = int(particle['radius'] * 2 + 10)
            if size > 0:
                surf = pygame.Surface((size, size), pygame.SRCALPHA)
                pygame.draw.circle(surf, color, (size // 2, size // 2), int(particle['radius']), 3)
                self.screen.blit(surf, (mic_x - size // 2, mic_y - size // 2))
        
        # Draw main microphone icon with 3D effect
        if self.recording:
            # Recording state - glowing red mic
            base_color = (255, 50, 50)
            pulse = 0.8 + 0.2 * math.sin(self.animation_time * 8)
        elif self.is_processing:
            # Thinking state - rotating gradient
            base_color = (255, 200, 50)
            pulse = 0.9 + 0.1 * math.sin(self.animation_time * 4)
        else:
            # Idle state - subtle cyan
            base_color = self.accent_color
            pulse = 0.7
        
        # Draw 3D mic body
        mic_size = int(35 * pulse)
        
        # Shadow layer (behind)
        shadow_offset = 4
        pygame.draw.circle(self.screen, (20, 20, 20), 
                          (mic_x + shadow_offset, mic_y + shadow_offset), mic_size + 5)
        
        # Outer glow
        for i in range(3, 0, -1):
            alpha = int(100 / i)
            glow_color = (*base_color, alpha)
            glow_surf = pygame.Surface((mic_size * 3, mic_size * 3), pygame.SRCALPHA)
            pygame.draw.circle(glow_surf, glow_color, 
                             (mic_size * 3 // 2, mic_size * 3 // 2), 
                             mic_size + i * 8)
            self.screen.blit(glow_surf, (mic_x - mic_size * 3 // 2, mic_y - mic_size * 3 // 2))
        
        # Main mic circle (gradient effect via multiple circles)
        for i in range(5):
            shade = tuple(max(0, c - i * 20) for c in base_color)
            pygame.draw.circle(self.screen, shade, (mic_x, mic_y - i), mic_size - i * 2)
        
        # Highlight
        highlight_offset = int(mic_size * 0.3)
        pygame.draw.circle(self.screen, (255, 255, 255), 
                          (mic_x - highlight_offset, mic_y - highlight_offset), 
                          mic_size // 4)
        
        # Mic stand/stem
        stem_width = 12
        stem_height = 20
        stem_rect = pygame.Rect(mic_x - stem_width // 2, mic_y + mic_size - 5, 
                                stem_width, stem_height)
        pygame.draw.rect(self.screen, base_color, stem_rect, border_radius=6)
        
        # Base
        base_width = 30
        base_height = 8
        base_rect = pygame.Rect(mic_x - base_width // 2, mic_y + mic_size + stem_height - 8,
                                base_width, base_height)
        pygame.draw.rect(self.screen, base_color, base_rect, border_radius=4)
        
        # Rotating thinking indicator if processing
        if self.is_processing:
            for i in range(8):
                angle = (self.animation_time * 3 + i * math.pi / 4) % (2 * math.pi)
                dot_x = mic_x + int(55 * math.cos(angle))
                dot_y = mic_y + int(55 * math.sin(angle))
                alpha = int(255 * (0.3 + 0.7 * ((i + self.animation_time * 4) % 8) / 8))
                dot_color = (*self.accent_color, alpha)
                dot_surf = pygame.Surface((16, 16), pygame.SRCALPHA)
                pygame.draw.circle(dot_surf, dot_color, (8, 8), 6)
                self.screen.blit(dot_surf, (dot_x - 8, dot_y - 8))


    def draw_face(self):
        """Draw the minimalist robot face"""
        self.screen.fill(self.bg_color)
        
        center_x = self.screen_width // 2
        center_y = self.screen_height // 2
        
        scale = min(self.screen_width, self.screen_height) / 100
        
        # Draw eyes
        eye_width = int(20 * scale)
        eye_height = int(30 * scale * self.blink_scale)
        eye_y = center_y - int(20 * scale)
        
        # Left eye
        left_eye_rect = pygame.Rect(
            center_x - int(30 * scale) - eye_width // 2,
            eye_y - eye_height // 2,
            eye_width,
            eye_height
        )
        pygame.draw.rect(self.screen, self.accent_color, left_eye_rect, border_radius=int(5 * scale))
        
        # Right eye
        right_eye_rect = pygame.Rect(
            center_x + int(30 * scale) - eye_width // 2,
            eye_y - eye_height // 2,
            eye_width,
            eye_height
        )
        pygame.draw.rect(self.screen, self.accent_color, right_eye_rect, border_radius=int(5 * scale))
        
        # Draw mouth or waveform
        mouth_y = center_y + int(30 * scale)
        
        if self.is_speaking:
            waveform_width = int(80 * scale)
            waveform_height = int(20 * scale)
            bar_width = waveform_width / len(self.waveform_amplitudes)
            
            for i, amplitude in enumerate(self.waveform_amplitudes):
                bar_height = amplitude * waveform_height
                x = center_x - waveform_width // 2 + i * bar_width
                y_top = mouth_y - bar_height // 2
                
                if bar_height > 1:
                    pygame.draw.rect(
                        self.screen,
                        self.accent_color,
                        (int(x), int(y_top), max(2, int(bar_width - 1)), int(bar_height))
                    )
        else:
            mouth_width = int(30 * scale)
            mouth_height = int(5 * scale * self.current_mouth_scale)
            
            if self.current_expression == "neutral" or not self.is_speaking:
                pygame.draw.line(
                    self.screen,
                    self.accent_color,
                    (center_x - mouth_width, mouth_y),
                    (center_x + mouth_width, mouth_y),
                    int(3 * scale)
                )
            elif self.current_expression == "happy":
                points = []
                for i in range(20):
                    t = i / 19
                    x = center_x - mouth_width + (2 * mouth_width * t)
                    y = mouth_y + np.sin(t * np.pi) * mouth_height * 2
                    points.append((x, y))
                
                if len(points) > 1:
                    pygame.draw.lines(self.screen, self.accent_color, False, points, int(3 * scale))
        
        # Draw 3D mic animation in bottom right
        self.draw_3d_mic_animation()
        
        pygame.display.flip()


    def check_services(self):
        """Check if all services are running"""
        services = {
            "STT": self.stt_url,
            "TTS": self.tts_url,
            "LLM": self.llm_url
        }
        
        for service_name, url in services.items():
            try:
                response = requests.get(f"{url}/health", timeout=2)
                if response.status_code == 200:
                    print(f"✓ {service_name} service is running")
                else:
                    print(f"✗ {service_name} service returned status {response.status_code}")
            except Exception as e:
                print(f"✗ {service_name} service is not available")


    def run(self):
        """Main application loop"""
        print("=" * 70)
        print("🤖 KAIRA - Knowledge-based Articulated Intelligent Robotic Assistant")
        print("=" * 70)
        print("\n🎮 CONTROLS:")
        print("  SPACE  → Start/Stop Recording")
        print("  ESC    → Exit")
        print("\n✨ Features:")
        print("  • Space bar toggle recording (like your other version!)")
        print("  • 3D mic animation in bottom right")
        print("  • Perplexity-style pulse effects when active")
        print("=" * 70 + "\n")
        
        self.start_audio_input_stream()
        
        print("🚀 KAIRA is ready!\n")
        
        running = True
        
        while running:
            dt = self.clock.tick(60) / 1000.0
            
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_SPACE:
                        # SPACE BAR TOGGLE - Just like the other code!
                        if self.recording:
                            self.stop_recording()
                        else:
                            self.start_recording()
            
            self.update_animations(dt)
            self.draw_face()
        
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
        
        print("✅ Cleanup complete - Goodbye!")



def main():
    """Main function to run KAIRA face application"""
    try:
        kaira = KAIRAFace()
        kaira.run()
    except KeyboardInterrupt:
        print("\n\n⚡ KAIRA interrupted - Shutting down gracefully...")
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()



if __name__ == "__main__":
    main()
