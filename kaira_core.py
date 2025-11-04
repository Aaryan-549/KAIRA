# kaira_core.py

import pyaudio
import numpy as np
import threading
import time
import logging
import zmq
import json
import queue
from stt_processor import STTProcessor
from webrtc_client import WebRTCClient 

# --- Setup Logger (Unchanged) ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- ZMQ URLs (Unchanged) ---
AI_PROMPT_PUSH_URL = "ipc:///tmp/ai_prompt_stream"
AI_TRANSCRIPTION_SUB_URL = "ipc:///tmp/ai_transcription_stream"

class KAIRACore:
    def __init__(self):
        # --- State (Unchanged) ---
        self.state = {
            'display_text': "",
            'kaira_response_text': "",
            'normalized_amplitude': 0.0,
            'is_final_sentence': False,
            'is_kaira_speaking': False,
            'last_sentence_time': 0,
            'listening_state': 'WAITING', # 'WAITING' or 'LISTENING'
        }
        self.state_lock = threading.Lock()
        
        # --- Audio Settings (MODIFIED) ---
        self.chunk = 2048
        self.sample_rate = 16000 # For STT
        self.channels = 1
        self.is_listening = False
        self.is_recording = False # <-- NEW: Spacebar state
        
        # --- NEW: Single Shared PyAudio Instance ---
        self.p_audio = pyaudio.PyAudio()
        self.input_stream = None
        # --- END NEW ---

        # --- STT Processor (MODIFIED) ---
        # Removed the wakeword callback
        self.stt_processor = STTProcessor(
            on_realtime_text=self._on_stt_realtime,
            on_full_sentence_text=self._on_stt_full_sentence
        )
        
        # --- ZMQ Sockets (Unchanged) ---
        logger.info("Initializing ZMQ sockets...")
        self.zmq_context = zmq.Context()
        self.prompt_pusher = self.zmq_context.socket(zmq.PUSH)
        self.prompt_pusher.connect(AI_PROMPT_PUSH_URL)
        self.transcription_sub = self.zmq_context.socket(zmq.SUB)
        self.transcription_sub.connect(AI_TRANSCRIPTION_SUB_URL)
        self.transcription_sub.subscribe(b"ai_transcription")
        
        self.transcription_thread = threading.Thread(
            target=self._transcription_subscriber_worker, 
            daemon=True
        )
        
        # --- Audio Playback & WebRTC Client Setup (MODIFIED) ---
        self.audio_playback_queue = queue.Queue()
        self.playback_stream = None # Will be created in its thread
        self.audio_playback_thread = threading.Thread(
            target=self._audio_playback_worker,
            daemon=True
        )
        self.webrtc_client = WebRTCClient(self.audio_playback_queue)
        # --- END MODIFIED ---
        
        print("KAIRA Core initialized.")

    # --- Audio Playback Thread (MODIFIED) ---
    def _audio_playback_worker(self):
        """
        Runs in a thread, initializes speaker output, and plays audio.
        """
        logger.info("Audio playback worker started.")
        
        # Initialize audio output HERE, using the shared PyAudio instance
        self.playback_stream = self.p_audio.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=24000, # Gemini's audio sample rate
            output=True
        )
        
        while self.is_listening:
            try:
                chunk = self.audio_playback_queue.get(timeout=1.0)
                if chunk is None: break
                if self.playback_stream:
                    self.playback_stream.write(chunk)
            except queue.Empty:
                continue
            except Exception as e:
                if self.is_listening:
                    logger.error(f"Audio playback error: {e}")
        
        logger.info("Audio playback worker stopping...")
        if self.playback_stream:
            self.playback_stream.stop_stream()
            self.playback_stream.close()
        # DO NOT terminate self.p_audio here
        logger.info("Audio playback worker stopped.")

    # --- ZMQ Subscription Worker (Unchanged) ---
    def _transcription_subscriber_worker(self):
        logger.info(f"Listening for AI transcriptions on {AI_TRANSCRIPTION_SUB_URL}")
        while self.is_listening:
            try:
                topic, payload = self.transcription_sub.recv_multipart()
                data = json.loads(payload.decode())
                
                with self.state_lock:
                    if data['type'] == 'chunk':
                        text_chunk = data['text']
                        if not self.state['is_kaira_speaking']:
                            self.state['is_kaira_speaking'] = True
                            self.state['display_text'] = ""
                            self.state['is_final_sentence'] = False
                        self.state['kaira_response_text'] += text_chunk
                    elif data['type'] == 'final':
                        self.state['is_kaira_speaking'] = False
                        self.state['last_sentence_time'] = time.time()
            except zmq.ZMQError as e:
                if not self.is_listening: break 
                logger.error(f"ZMQ Error in transcription worker: {e}")
            except Exception as e:
                logger.error(f"Error in transcription worker: {e}")
        logger.info("Transcription subscriber worker stopped.")

    # --- NEW: Audio Input Methods (Added Back) ---
    def start_audio_input_stream(self):
        """Start the audio input stream for listening"""
        if not self.p_audio:
            logger.error("PyAudio not initialized.")
            return
        try:
            self.input_stream = self.p_audio.open(
                format=pyaudio.paInt16,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                frames_per_buffer=self.chunk,
                stream_callback=self.audio_input_callback
            )
            self.input_stream.start_stream()
            logger.info(f"Audio input stream started (Rate: {self.sample_rate}Hz)")
        except Exception as e:
            logger.error(f"Error starting audio input stream: {e}")

    def audio_input_callback(self, in_data, frame_count, time_info, status):
        """Audio input callback to process amplitude and feed STT"""
        try:
            # Only feed audio to STT if spacebar is pressed
            if self.is_recording and self.stt_processor:
                self.stt_processor.feed_audio(in_data)
                
            # We can still calculate amplitude for the UI if we want
            audio_data = np.frombuffer(in_data, dtype=np.int16)
            # ... (amplitude logic can go here if needed) ...
            
        except Exception as e:
            logger.error(f"Audio input callback error: {e}")
        return (in_data, pyaudio.paContinue)
    # --- END NEW ---
            
    # --- STT Callbacks (MODIFIED) ---
    # _on_stt_wakeword is GONE
    
    def _on_stt_realtime(self, text):
        with self.state_lock:
            # Only update if we are actively listening
            if self.state['listening_state'] == 'LISTENING':
                self.state['display_text'] = text
                self.state['is_final_sentence'] = False

    def _on_stt_full_sentence(self, text):
        with self.state_lock:
            self.state['display_text'] = text
            self.state['last_sentence_time'] = time.time()
            self.state['is_final_sentence'] = True
            # We don't change listening_state here, spacebar release does
            self.state['is_kaira_speaking'] = True 
            self.state['kaira_response_text'] = ""
        try:
            logger.info(f"Sending prompt to AI: '{text}'")
            payload = {"prompt": text, "timestamp": time.time()}
            self.prompt_pusher.send_json(payload)
        except Exception as e:
            logger.error(f"Failed to send prompt via ZMQ: {e}")
            with self.state_lock:
                self.state['is_kaira_speaking'] = False
                self.state['kaira_response_text'] = "Error: Could not connect to AI."

    # --- NEW: Spacebar Control Methods ---
    def start_recording(self):
        logger.info("--- Spacebar PRESSED: Recording START ---")
        self.is_recording = True
        with self.state_lock:
            self.state['listening_state'] = 'LISTENING'
            self.state['display_text'] = "..." 
            self.state['is_final_sentence'] = False
            self.state['kaira_response_text'] = "" # Clear old AI response

    def stop_recording(self):
        logger.info("--- Spacebar RELEASED: Recording STOP ---")
        self.is_recording = False
        with self.state_lock:
            self.state['listening_state'] = 'WAITING'
    # --- END NEW ---

    # --- Public Methods (MODIFIED) ---
    def get_state(self):
        with self.state_lock:
            return self.state.copy()

    def start(self):
        """Start all core services."""
        print("Starting KAIRA Core services...")
        self.is_listening = True 
        
        # 1. Start STT (no mic)
        self.stt_processor.start()
        
        # 2. Start ZMQ thread
        self.transcription_thread.start()

        # 3. Start Playback thread (opens audio output)
        self.audio_playback_thread.start()
        
        # 4. Start WebRTC client (networking)
        self.webrtc_client.start()
        
        # 5. Start Mic Input Stream (opens audio input)
        self.start_audio_input_stream()

        print("🚀 KAIRA Core is running (waiting for spacebar).")

    def stop(self):
        """Stop all core services."""
        print("\n🧹 Stopping KAIRA Core services...")
        self.is_listening = False 
        
        if self.stt_processor:
            self.stt_processor.stop()
            
        # Stop WebRTC Client & Playback
        self.webrtc_client.stop()
        self.audio_playback_queue.put(None) # Stop playback worker
        self.audio_playback_thread.join(timeout=1.0)
            
        # Close ZMQ Sockets
        if self.transcription_thread:
             self.transcription_thread.join(timeout=1.0)
        self.prompt_pusher.close()
        self.transcription_sub.close()
        self.zmq_context.term()
        
        # --- NEW: Stop Mic Input Stream ---
        if self.input_stream:
            self.input_stream.stop_stream()
            self.input_stream.close()
        # --- END NEW ---
        
        # --- NEW: Terminate the single PyAudio instance ---
        if self.p_audio:
            self.p_audio.terminate()
        # --- END NEW ---
        
        print("✅ KAIRA Core stopped.")