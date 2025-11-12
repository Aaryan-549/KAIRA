# main_headless.py
"""
KAIRA Core in Headless Mode (No Pygame UI)
Runs the backend and publishes state updates via ZMQ for React frontend
"""

import sys
import traceback
import threading
import time
import zmq
import json
import logging
from kaira_core import KAIRACore

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ZMQ Publisher for UI updates (port 5559)
UI_STATE_PUB_URL = "tcp://127.0.0.1:5559"


class HeadlessKAIRA:
    """Headless version of KAIRA that publishes state for React frontend"""

    def __init__(self):
        self.core = KAIRACore()
        self.running = False

        # ZMQ Publisher for UI state
        self.zmq_context = zmq.Context()
        self.ui_publisher = self.zmq_context.socket(zmq.PUB)
        self.ui_publisher.bind(UI_STATE_PUB_URL)
        logger.info(f"UI State publisher bound to {UI_STATE_PUB_URL}")

        # Give subscribers time to connect
        time.sleep(0.5)

    def publish_state(self, msg_type, data):
        """Publish state updates to React frontend via ZMQ"""
        try:
            message = {
                'type': msg_type,
                **data
            }
            self.ui_publisher.send_json(message)
        except Exception as e:
            logger.error(f"Error publishing state: {e}")

    def state_monitor_worker(self):
        """Monitor core state and publish updates"""
        logger.info("State monitor worker started")
        last_state = {}
        last_status_change_time = time.time()
        status_debounce_threshold = 0.3  # Minimum 300ms between status changes
        last_ai_response_time = time.time()
        speaking_timeout = 3.0  # Force idle after 3 seconds of no new AI chunks

        while self.running:
            try:
                # Get current state from core
                with self.core.state_lock:
                    current_state = self.core.state.copy()

                # Check for state changes and publish updates
                if current_state.get('display_text') != last_state.get('display_text'):
                    text = current_state['display_text']
                    is_final = current_state.get('is_final_sentence', False)
                    logger.info(f"Publishing user_transcript: {text} (final={is_final})")
                    self.publish_state('user_transcript', {'text': text, 'is_final': is_final})

                if current_state.get('kaira_response_text') != last_state.get('kaira_response_text'):
                    text = current_state['kaira_response_text']
                    # Check if this is the final response (is_kaira_speaking just turned False)
                    is_final = (last_state.get('is_kaira_speaking', False) and not current_state.get('is_kaira_speaking', False))
                    logger.info(f"Publishing ai_response: {text[:50]}... (final={is_final})")
                    self.publish_state('ai_response', {'text': text, 'is_final': is_final})
                    last_ai_response_time = time.time()  # Update last chunk time

                if current_state.get('normalized_amplitude') != last_state.get('normalized_amplitude'):
                    self.publish_state('audio_amplitude', {
                        'amplitude': current_state['normalized_amplitude']
                    })

                # NEW: Publish conversation_active state
                if current_state.get('conversation_active') != last_state.get('conversation_active'):
                    is_active = current_state.get('conversation_active', False)
                    logger.info(f"Publishing conversation_active: {is_active}")
                    self.publish_state('conversation_active', {'active': is_active})

                # TIMEOUT CHECK: Force clear is_kaira_speaking if stuck
                is_speaking = current_state.get('is_kaira_speaking')
                if is_speaking:
                    time_since_last_chunk = time.time() - last_ai_response_time
                    if time_since_last_chunk > speaking_timeout:
                        logger.warning(f"Speaking timeout reached ({time_since_last_chunk:.1f}s) - forcing is_kaira_speaking=False")
                        with self.core.state_lock:
                            self.core.state['is_kaira_speaking'] = False
                        current_state['is_kaira_speaking'] = False
                        is_speaking = False

                # Determine current status (priority order: speaking > listening > thinking > idle)
                # Priority 1: Check if AI is speaking
                if is_speaking:
                    new_status = 'speaking'
                # Priority 2: Check if user is speaking/listening
                elif current_state.get('listening_state') == 'LISTENING' or self.core.is_recording:
                    new_status = 'listening'
                # Priority 3: Check if processing
                elif current_state.get('listening_state') == 'PROCESSING':
                    new_status = 'thinking'
                # Priority 4: Default to idle
                else:
                    new_status = 'idle'

                # Debounce status changes to prevent rapid flipping
                old_status = last_state.get('_computed_status', 'idle')
                current_time = time.time()
                time_since_last_change = current_time - last_status_change_time

                if new_status != old_status:
                    # Allow immediate transitions to higher-priority states
                    # or if enough time has passed since last change
                    priority_order = {'speaking': 3, 'listening': 2, 'thinking': 1, 'idle': 0}
                    is_higher_priority = priority_order.get(new_status, 0) > priority_order.get(old_status, 0)

                    if is_higher_priority or time_since_last_change >= status_debounce_threshold:
                        logger.info(f"Status changed: {old_status} -> {new_status} (is_kaira_speaking={is_speaking})")
                        self.publish_state('status', {'status': new_status})
                        current_state['_computed_status'] = new_status
                        last_status_change_time = current_time
                    else:
                        # Keep old status to prevent rapid flipping (debounced)
                        logger.debug(f"Status transition debounced: {old_status} -> {new_status} (waited {time_since_last_change:.3f}s)")
                        current_state['_computed_status'] = old_status
                else:
                    # No change - keep current status
                    current_state['_computed_status'] = old_status

                last_state = current_state
                time.sleep(0.05)  # 20Hz update rate

            except Exception as e:
                logger.error(f"Error in state monitor: {e}")
                time.sleep(0.1)

        logger.info("State monitor worker stopped")

    def run(self):
        """Run KAIRA in headless mode"""
        try:
            self.running = True

            # Start core services
            self.core.start()
            logger.info("KAIRA Core started in headless mode")

            # Start state monitoring thread
            state_thread = threading.Thread(target=self.state_monitor_worker, daemon=True)
            state_thread.start()

            # Publish initial state
            self.publish_state('status', {'status': 'idle'})

            print("\n" + "="*60)
            print("  KAIRA HEADLESS MODE - Ready for React Frontend")
            print("="*60)
            print(f"  Publishing state updates on: {UI_STATE_PUB_URL}")
            print("  Press Ctrl+C to stop")
            print("="*60 + "\n")

            # Keep running until interrupted
            while self.running:
                time.sleep(0.1)

        except KeyboardInterrupt:
            logger.info("\nKAIRA interrupted - Shutting down gracefully...")
        except Exception as e:
            logger.error(f"Unhandled error: {e}")
            traceback.print_exc()
        finally:
            self.stop()

    def stop(self):
        """Stop all services"""
        self.running = False

        if self.core:
            self.core.stop()

        if self.ui_publisher:
            self.ui_publisher.close()

        if self.zmq_context:
            self.zmq_context.term()

        logger.info("KAIRA headless mode shut down completely")


def main():
    """Main function to run KAIRA in headless mode"""
    headless = HeadlessKAIRA()
    headless.run()
    sys.exit(0)


if __name__ == "__main__":
    main()
