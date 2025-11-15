"""
KAIRA UI Demo - Standalone version for testing camera integration
This runs the UI without requiring wake word detection or other services
"""

import pygame
import sys
import os

# Set environment variable to skip heavy imports
os.environ['KAIRA_DEMO_MODE'] = '1'

# Mock KAIRA Core for demo purposes
class MockCore:
    def __init__(self):
        self.recording = False
        self.mic_active = False
        self.current_text = ""
        self.kaira_response = ""
        self.is_speaking = False
        self.audio_amplitude = 0.0
    
    def get_state(self):
        """Return current state for UI updates"""
        return {
            'listening_state': 'WAITING',  # WAITING, WAKE_WORD_DETECTED, LISTENING, PROCESSING
            'current_text': self.current_text,
            'display_text': self.current_text,
            'kaira_response': self.kaira_response,
            'kaira_response_text': self.kaira_response,
            'is_final_sentence': False,
            'is_kaira_speaking': self.is_speaking,
            'normalized_amplitude': self.audio_amplitude,
            'last_sentence_time': 0
        }
    
    def start_recording(self):
        print("🎤 [DEMO] Microphone activated")
        self.recording = True
        self.mic_active = True
    
    def stop_recording(self):
        print("🎤 [DEMO] Microphone deactivated")
        self.recording = False
        self.mic_active = False

# Import the KAIRA UI
from kaira_ui import KAIRAUI

def main():
    print("=" * 70)
    print("🎨 KAIRA UI DEMO - Camera Integration Showcase")
    print("=" * 70)
    print()
    print("📋 This demo shows the scrollable two-page UI:")
    print("   • Page 1: KAIRA Dashboard")
    print("   • Page 2: Camera Service Launcher")
    print()
    print("🎮 Controls:")
    print("   • Mouse Wheel: Scroll up/down")
    print("   • UP/DOWN Arrow Keys: Navigate pages")
    print("   • Scrollbar: Click and drag")
    print("   • Launch Button (Page 2): Start photo booth")
    print("   • ESC: Exit demo")
    print()
    print("⚠️  Note: This is a UI-only demo.")
    print("   Voice features are disabled in demo mode.")
    print()
    print("-" * 70)
    
    # Create mock core
    mock_core = MockCore()
    
    try:
        # Initialize UI with mock core
        print("🎨 Initializing UI...")
        ui = KAIRAUI(mock_core)
        
        print("✅ UI initialized successfully!")
        print("🎬 Starting main loop...")
        print()
        print("=" * 70)
        print("🚀 KAIRA UI is now running!")
        print("=" * 70)
        print()
        
        # Run the UI
        ui.run()
        
        print("\n✅ Demo completed successfully!")
        
    except KeyboardInterrupt:
        print("\n\n⚡ Demo interrupted by user")
    except Exception as e:
        print(f"\n❌ Error during demo: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
