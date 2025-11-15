import pyaudio
import numpy as np
import threading
import time
import logging
import zmq
import json
import queue
import os
from openwakeword.model import Model
from stt_processor import STTProcessor
from webrtc_client import WebRTCClient 

# --- Setup Logger ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- ZMQ URLs ---
AI_PROMPT_PUSH_URL = "tcp://127.0.0.1:5557"
AI_TRANSCRIPTION_SUB_URL = "tcp://127.0.0.1:5556"

class KAIRACore:
    def __init__(self):
        # --- State ---
        self.state = {
            'display_text': "",
            'kaira_response_text': "",
            'normalized_amplitude': 0.0,
            'is_final_sentence': False,
            'is_kaira_speaking': False,
            'last_sentence_time': 0,
            'listening_state': 'WAITING',
            'in_conversation_mode': False,  # NEW: Track if in active conversation
        }
        self.state_lock = threading.Lock()
        self.cached_state = self.state.copy()  # Cache for UI polling (reduce lock contention)
        self.last_cache_time = 0  # Last time cache was updated
        self.ai_response_timeout = 3.0  # 3 seconds
        self.ai_response_start_time = 0

        # --- Conversation Mode Settings ---
        self.conversation_mode_timeout = 10.0  # 10 seconds of inactivity
        self.last_activity_time = 0
        self.conversation_mode_timer = None

        # --- Audio Settings ---
        self.chunk = 2048
        self.sample_rate = 16000
        self.channels = 1
        self.is_listening = False
        self.is_recording = False
        self.p_audio = pyaudio.PyAudio()
        self.input_stream = None

        # --- Recording Timeout Settings ---
        self.recording_timeout = 30.0  # 30 seconds max recording time
        self.recording_timer = None

        # --- Noise Filter Settings ---
        self.noise_threshold = 200  # RMS threshold for noise filtering (lowered from 500)
        self.min_speech_chunks = 3  # Need 3 consecutive chunks above threshold to consider it speech
        self.consecutive_speech_chunks = 0  # Counter for consecutive chunks above threshold
        self.speech_detected = False  # Flag to track if we've detected actual speech
        self.rms_log_counter = 0  # Counter for periodic RMS logging

        # --- Wake Word Detection ---
        self.wake_word_threshold = 0.01  # Lowered from 3.5
        self.wake_word_model_path = os.path.join(os.path.dirname(__file__), "hey_kairaa.onnx")
        logger.info(f"Initializing wake word detector with model: {self.wake_word_model_path}")
        self.wake_word_detector = Model(wakeword_models=[self.wake_word_model_path], inference_framework='onnx')
        logger.info("Wake word detector initialized successfully")

        # --- STT Processor ---
        self.stt_processor = STTProcessor(
            on_realtime_text=self._on_stt_realtime,
            on_full_sentence_text=self._on_stt_full_sentence
        )
        
        # --- ZMQ Sockets ---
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
        
        # --- Audio Playback & WebRTC ---
        self.audio_playback_queue = queue.Queue()
        self.playback_stream = None
        self.audio_playback_thread = threading.Thread(
            target=self._audio_playback_worker,
            daemon=True
        )
        self.webrtc_client = WebRTCClient(self.audio_playback_queue)

        # --- STT Results Queue (lock-free) ---
        self.stt_results_queue = queue.Queue()
        self.stt_processing_thread = threading.Thread(
            target=self._process_stt_results,
            daemon=True
        )
        
        print("KAIRA Core initialized.")

    def _audio_playback_worker(self):
        """Runs in a thread, initializes speaker output, and plays audio."""
        logger.info("Audio playback worker started.")
        self.playback_stream = self.p_audio.open(
            format=pyaudio.paInt16, 
            channels=1, 
            rate=24000, 
            output=True
        )
        while self.is_listening:
            try:
                chunk = self.audio_playback_queue.get(timeout=1.0)
                if chunk is None:
                    break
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
        logger.info("Audio playback worker stopped.")

    def _transcription_subscriber_worker(self):
        """Listens for AI text and updates the state."""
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

                        logger.info("✅ AI response finished")

                        # NEW: Auto-start recording if in conversation mode
                        if self.state['in_conversation_mode']:
                            logger.info("🔄 Conversation mode active: Scheduling auto-start recording in 1.5 seconds...")
                            # Start recording after delay to allow KAIRA's audio to finish playing
                            threading.Timer(1.5, self._auto_start_recording).start()
                        else:
                            logger.info("⏸️ Not in conversation mode - waiting for wake word")

            except zmq.ZMQError as e:
                if not self.is_listening:
                    break
                logger.error(f"ZMQ Error in transcription worker: {e}")
            except Exception as e:
                logger.error(f"Error in transcription worker: {e}")

        logger.info("Transcription subscriber worker stopped.")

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
        """Audio input callback to process wake word detection and feed STT"""
        try:
            # Convert audio data to numpy array for wake word detection
            audio_array = np.frombuffer(in_data, dtype=np.int16)

            # If currently recording, apply noise filtering before feeding to STT
            if self.is_recording and self.stt_processor:
                # Calculate RMS (Root Mean Square) amplitude for noise detection
                rms = np.sqrt(np.mean(np.square(audio_array.astype(np.float32))))

                # Periodic RMS logging for debugging (every 30 chunks = ~1 second)
                self.rms_log_counter += 1
                if self.rms_log_counter >= 30:
                    logger.info(f"🎤 Audio level: RMS={rms:.0f} (threshold={self.noise_threshold})")
                    self.rms_log_counter = 0

                # Check if this chunk exceeds noise threshold
                if rms > self.noise_threshold:
                    self.consecutive_speech_chunks += 1

                    # Log when we first detect potential speech
                    if self.consecutive_speech_chunks == 1:
                        logger.info(f"🔊 Potential speech detected (RMS: {rms:.0f})")

                    # Once we have enough consecutive chunks, mark speech as detected
                    if not self.speech_detected and self.consecutive_speech_chunks >= self.min_speech_chunks:
                        self.speech_detected = True
                        logger.info(f"✅ Speech confirmed after {self.consecutive_speech_chunks} consecutive chunks (RMS: {rms:.0f})")
                        # Reset inactivity timer when speech is detected
                        logger.info("🔄 Attempting to reset inactivity timer after speech detection...")
                        self._reset_inactivity_timer()
                else:
                    # Below threshold - reset counter if we haven't detected speech yet
                    if not self.speech_detected and self.consecutive_speech_chunks > 0:
                        logger.info(f"🔇 Below threshold, resetting counter (RMS: {rms:.0f})")
                    self.consecutive_speech_chunks = 0

                # Only feed audio to STT once speech has been confirmed
                if self.speech_detected:
                    self.stt_processor.feed_audio(in_data)
                else:
                    logger.debug(f"⏳ Waiting for speech confirmation ({self.consecutive_speech_chunks}/{self.min_speech_chunks} chunks)")
            # Otherwise, check for wake word
            elif not self.is_recording:
                # Predict wake word from audio chunk
                prediction = self.wake_word_detector.predict(audio_array)

                # Check if wake word was detected above threshold
                for model_name, score in prediction.items():
                    # Debug logging
                    if score > 0.1:
                        logger.debug(f"Wake word score: {score:.3f}")

                    if score >= self.wake_word_threshold:
                        logger.info(f"Wake word detected! Score: {score:.2f}")

                        # NEW: Enter conversation mode if not already in it
                        should_enter_convo = False
                        with self.state_lock:
                            if not self.state['in_conversation_mode']:
                                should_enter_convo = True

                        if should_enter_convo:
                            self._enter_conversation_mode()

                        # Trigger recording
                        self.start_recording()
                        # Feed this audio chunk to STT immediately
                        if self.stt_processor:
                            self.stt_processor.feed_audio(in_data)
                        break

        except Exception as e:
            logger.error(f"Audio input callback error: {e}")

        return (in_data, pyaudio.paContinue)

    # --- STT Callbacks ---
    def _enter_conversation_mode(self):
        """Enter conversation mode after wake word detected."""
        with self.state_lock:
            self.state['in_conversation_mode'] = True
            self.last_activity_time = time.time()
        logger.info("💬 Entered conversation mode - auto-listen enabled")
        self._start_inactivity_timer()

    def _exit_conversation_mode(self):
        """Exit conversation mode and return to wake word detection."""
        with self.state_lock:
            self.state['in_conversation_mode'] = False
            self.state['listening_state'] = 'WAITING'
        logger.info("🔴 Exited conversation mode - wake word required to resume")
        self._cancel_inactivity_timer()

    def _start_inactivity_timer(self):
        """Start the conversation inactivity timer."""
        self._cancel_inactivity_timer()
        self.conversation_mode_timer = threading.Timer(
            self.conversation_mode_timeout,
            self._on_conversation_timeout
        )
        self.conversation_mode_timer.daemon = True
        self.conversation_mode_timer.start()
        logger.debug(f"⏱️ Inactivity timer started/reset ({self.conversation_mode_timeout}s)")

    def _cancel_inactivity_timer(self):
        """Cancel the inactivity timer."""
        if self.conversation_mode_timer:
            self.conversation_mode_timer.cancel()
            self.conversation_mode_timer = None

    def _reset_inactivity_timer(self):
        """Reset the inactivity timer (called on user activity)."""
        # Check conversation mode WITHOUT holding lock during timer operations
        with self.state_lock:
            in_conversation_mode = self.state['in_conversation_mode']
            if in_conversation_mode:
                self.last_activity_time = time.time()

        # Start timer outside of lock to prevent deadlock
        if in_conversation_mode:
            self._start_inactivity_timer()
            logger.info("🔄 Activity detected - resetting inactivity timer")
        else:
            logger.debug("⚠️ Timer reset skipped - not in conversation mode")

    def _on_conversation_timeout(self):
        """Called when conversation times out due to inactivity."""
        logger.info(f"⏱️ Conversation timeout - {self.conversation_mode_timeout} seconds of inactivity")
        self._exit_conversation_mode()
        self.stop_recording()

    def _on_recording_timeout(self):
        """Called when recording exceeds max duration - automatically submit prompt."""
        logger.info(f"⏱️ Recording timeout - {self.recording_timeout} seconds reached, forcing finalization...")

        # Feed silence to trigger VAD to detect end of speech
        # This makes the STT finalize the current transcription
        try:
            if self.stt_processor and self.stt_processor.recorder:
                # Create 1 second of silence (16000 Hz * 1 second * 2 bytes per sample)
                silence = b'\x00\x00' * 16000

                # Feed silence in chunks to trigger VAD
                chunk_size = 2048 * 2  # 2048 samples * 2 bytes
                for i in range(0, len(silence), chunk_size):
                    chunk = silence[i:i+chunk_size]
                    self.stt_processor.feed_audio(chunk)

                logger.info("✅ Fed silence to STT to trigger finalization")
        except Exception as e:
            logger.error(f"⚠️ Error feeding silence to STT: {e}")

        # Stop recording - this will stop feeding new audio
        self.stop_recording()

    def _auto_start_recording(self):
        """Auto-start recording in conversation mode."""
        with self.state_lock:
            if not self.state['in_conversation_mode']:
                logger.info("⚠️ Auto-start cancelled: Not in conversation mode")
                return  # Conversation mode was exited
            if self.is_recording:
                logger.info("⚠️ Auto-start cancelled: Already recording")
                return  # Already recording

        # Start recording and reset inactivity timer
        logger.info("🎙️ Auto-starting recording in conversation mode...")
        self.start_recording()
        self._reset_inactivity_timer()

    def _on_stt_realtime(self, text):
        """Realtime STT callback — handles normal text and voice stop command."""
        if not text:
            return

        normalized = text.lower().strip()

        # 🔴 STOP COMMAND via STT (works even in middle of speech)
        if "stop kaira" in normalized:
            logger.info("🛑 'Stop Kaira' detected in speech — halting listening and exiting conversation mode.")
            self.stop_recording()
            self._exit_conversation_mode()
            if self.state_lock.acquire(timeout=0.5):
                try:
                    self.state['display_text'] = ""
                    self.state['is_final_sentence'] = True
                    self.state['listening_state'] = "WAITING"
                finally:
                    self.state_lock.release()
            return

        # 🧠 Normal real-time text handling during active listening
        # Use non-blocking lock - skip update if UI is holding lock
        if self.state_lock.acquire(blocking=False):
            try:
                if self.state['listening_state'] == 'LISTENING':
                    self.state['display_text'] = text
                    self.state['is_final_sentence'] = False
                    logger.debug(f"📝 Realtime text updated: '{text[:30]}...'")
                    # Reset inactivity timer on user speech
                    should_reset = self.state['in_conversation_mode']
            finally:
                self.state_lock.release()

            if should_reset:
                self._reset_inactivity_timer()
        else:
            logger.debug(f"⚠️ Skipped realtime update (UI holding lock): '{text[:30]}...'")


    def _process_stt_results(self):
        """Process STT results from the queue without lock contention."""
        logger.info("STT results processing thread started.")
        while self.is_listening:
            try:
                # Wait for a sentence from the queue
                text = self.stt_results_queue.get(timeout=1.0)

                logger.info(f"🔒 Processing STT result: '{text}' - attempting to acquire lock...")

                # Try to acquire lock with timeout to detect UI monopolization
                lock_acquired = self.state_lock.acquire(timeout=5.0)

                if not lock_acquired:
                    logger.error("❌ CRITICAL DEADLOCK: Could not acquire state_lock after 5 seconds!")
                    logger.error("   UI thread (get_state at 60 FPS) is monopolizing the lock.")
                    logger.error("   Skipping this STT result. KAIRA will appear unresponsive.")
                    continue

                try:
                    should_reset_timer = self.state['in_conversation_mode']
                    self.state['display_text'] = text
                    self.state['last_sentence_time'] = time.time()
                    self.state['is_final_sentence'] = True
                    self.state['is_kaira_speaking'] = True
                    self.state['kaira_response_text'] = ""
                    self.ai_response_start_time = time.time()
                    logger.info(f"✅ Lock acquired and state updated successfully")
                finally:
                    self.state_lock.release()

                # Reset inactivity timer
                if should_reset_timer:
                    logger.info("🔄 Full sentence detected - resetting timer...")
                    self._reset_inactivity_timer()

                # Send prompt to AI
                try:
                    logger.info(f"Sending prompt to AI: '{text}'")
                    payload = {"prompt": text, "timestamp": time.time()}
                    self.prompt_pusher.send_json(payload)
                except Exception as e:
                    logger.error(f"Failed to send prompt via ZMQ: {e}")
                    if self.state_lock.acquire(timeout=1.0):
                        try:
                            self.state['is_kaira_speaking'] = False
                            self.state['kaira_response_text'] = "Error: Could not connect to AI."
                        finally:
                            self.state_lock.release()

                # Stop recording
                self.stop_recording()

            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"❌ Error processing STT result: {e}")
                import traceback
                logger.error(traceback.format_exc())

        logger.info("STT results processing thread stopped.")

    def _on_stt_full_sentence(self, text):
        """
        Callback from STTProcessor for a full sentence.
        Simply pushes to queue - no locks needed!
        """
        logger.info(f"📥 _on_stt_full_sentence called with text: '{text}'")
        self.stt_results_queue.put(text)
        logger.info("✅ Sentence queued for processing")

    # --- Recording Control Methods ---
    def start_recording(self):
        """Starts recording with guard clause to prevent interruption"""
        with self.state_lock:
            # Don't start if AI is speaking OR if already recording
            if self.state['is_kaira_speaking']:
                logger.warning("🚫 Recording blocked: KAIRA is still speaking.")
                return
            if self.is_recording:
                logger.warning("🚫 Recording blocked: Already recording.")
                return

            logger.info("🎙️ Recording START")
            self.is_recording = True
            self.state['listening_state'] = 'LISTENING'
            self.state['display_text'] = "..."
            self.state['is_final_sentence'] = False
            self.state['kaira_response_text'] = ""

        # Reset noise filter counters
        self.consecutive_speech_chunks = 0
        self.speech_detected = False
        self.rms_log_counter = 0

        # Start recording timeout timer (12 seconds)
        if self.recording_timer:
            self.recording_timer.cancel()
        self.recording_timer = threading.Timer(self.recording_timeout, self._on_recording_timeout)
        self.recording_timer.daemon = True
        self.recording_timer.start()
        logger.info(f"⏱️ Recording timeout set for {self.recording_timeout} seconds")

    def stop_recording(self):
        """Stops recording"""
        if not self.is_recording:
            return

        logger.info("--- Recording STOP (auto-stopped) ---")
        self.is_recording = False
        with self.state_lock:
            self.state['listening_state'] = 'WAITING'

        # Cancel recording timeout timer
        if self.recording_timer:
            self.recording_timer.cancel()
            self.recording_timer = None
            logger.info("⏱️ Recording timeout timer cancelled")

        # Reset noise filter counters
        self.consecutive_speech_chunks = 0
        self.speech_detected = False
        self.rms_log_counter = 0

    # --- Public Methods ---
    def enable_conversation_mode(self):
        """Manually enable conversation mode (for button/keyboard triggers)."""
        with self.state_lock:
            already_in_convo = self.state['in_conversation_mode']

        if not already_in_convo:
            self._enter_conversation_mode()
            logger.info("🎯 Conversation mode manually enabled")
        else:
            logger.info("ℹ️ Already in conversation mode")

    def get_state(self):
        """
        Get a copy of the current state with minimal lock contention.
        Uses caching to avoid monopolizing the lock at 60 FPS.
        """
        current_time = time.time()

        # Only update cache every 16ms (60 FPS) to reduce lock contention
        if current_time - self.last_cache_time > 0.016:
            # Try non-blocking lock to avoid starving other threads
            if self.state_lock.acquire(blocking=False):
                try:
                    self.cached_state = self.state.copy()
                    self.last_cache_time = current_time
                finally:
                    self.state_lock.release()
            # If can't get lock, return stale cache (better than blocking)

        return self.cached_state.copy()

    def start(self):
        """Start all core services"""
        print("Starting KAIRA Core services...")
        self.is_listening = True
        self.stt_processor.start()
        self.transcription_thread.start()
        self.audio_playback_thread.start()
        self.stt_processing_thread.start()  # NEW: Start STT results processor
        self.webrtc_client.start()
        self.start_audio_input_stream()
        print("🚀 KAIRA Core is running (listening for wake word 'hey kaira').")

    def stop(self):
        """Stop all core services"""
        print("\n🧹 Stopping KAIRA Core services...")
        self.is_listening = False

        # Cancel conversation mode timer
        self._cancel_inactivity_timer()

        # Cancel recording timeout timer
        if self.recording_timer:
            self.recording_timer.cancel()
            self.recording_timer = None

        if self.stt_processor:
            self.stt_processor.stop()

        self.webrtc_client.stop()
        self.audio_playback_queue.put(None)
        self.audio_playback_thread.join(timeout=1.0)

        # Stop STT processing thread
        if self.stt_processing_thread:
            self.stt_processing_thread.join(timeout=1.0)

        if self.transcription_thread:
            self.transcription_thread.join(timeout=1.0)

        self.prompt_pusher.close()
        self.transcription_sub.close()
        self.zmq_context.term()

        if self.input_stream:
            self.input_stream.stop_stream()
            self.input_stream.close()

        if self.p_audio:
            self.p_audio.terminate()

        print("✅ KAIRA Core stopped.")