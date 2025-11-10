"""
Test script for KAIRA camera integration.
Tests the scroll-reveal camera panel without needing full KAIRA services.
"""

import pygame
import cv2
import numpy as np
import threading
import time

# Simple mock KAIRACore for testing
class MockKAIRACore:
    def __init__(self):
        self.state = {
            'normalized_amplitude': 0.0,
            'listening_state': 'WAITING',
            'display_text': '',
            'kaira_response_text': '',
            'is_final_sentence': False,
            'is_kaira_speaking': False,
            'last_sentence_time': time.time()
        }
    
    def get_state(self):
        return self.state
    
    def start_recording(self):
        print("Mock: Start recording called")
    
    def start(self):
        print("Mock: Core started")
    
    def stop(self):
        print("Mock: Core stopped")

def main():
    print("=" * 70)
    print("🧪 TESTING KAIRA CAMERA INTEGRATION")
    print("=" * 70)
    print("\n📝 Test Instructions:")
    print("  - The KAIRA dashboard should appear first")
    print("  - Scroll UP with mouse wheel to reveal camera panel")
    print("  - Scroll DOWN to hide it")
    print("  - Camera panel should smoothly slide in/out")
    print("  - No visible scrollbar should appear")
    print("  - ESC to exit")
    print("=" * 70 + "\n")
    
    # Import KAIRAUI
    from kaira_ui import KAIRAUI
    
    # Create mock core
    core = MockKAIRACore()
    
    # Create UI
    ui = KAIRAUI(core)
    
    # Run UI
    try:
        ui.run()
    except KeyboardInterrupt:
        print("\n\n⚡ Test interrupted")
    except Exception as e:
        print(f"\n❌ Test error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        ui.cleanup()
        print("✅ Test completed")

if __name__ == "__main__":
    main()
