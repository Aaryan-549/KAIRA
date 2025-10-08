#!/usr/bin/env python3
"""
KAIRA Service Launcher
Starts all required services for the KAIRA system
"""

import subprocess
import time
import sys
import os
import signal
import threading
from pathlib import Path

class KAIRALauncher:
    def __init__(self):
        self.processes = []
        self.running = True
        
    def start_service(self, script_name, service_name, port):
        """Start a service and return the process"""
        try:
            print(f"Starting {service_name} on port {port}...")
            
            # Check if script exists
            if not Path(script_name).exists():
                print(f"ERROR: {script_name} not found!")
                return None
            
            # Start the service
            process = subprocess.Popen([
                sys.executable, script_name
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            
            # Give it a moment to start
            time.sleep(2)
            
            # Check if it's still running
            if process.poll() is None:
                print(f"SUCCESS: {service_name} started successfully")
                return process
            else:
                print(f"ERROR: {service_name} failed to start")
                stdout, stderr = process.communicate()
                print(f"Error: {stderr.decode()}")
                return None
                
        except Exception as e:
            print(f"ERROR: Error starting {service_name}: {e}")
            return None
    
    def check_service_health(self, port, service_name):
        """Check if service is responding"""
        try:
            import requests
            response = requests.get(f"http://localhost:{port}/health", timeout=5)
            if response.status_code == 200:
                print(f"SUCCESS: {service_name} health check passed")
                return True
            else:
                print(f"WARNING: {service_name} health check failed: {response.status_code}")
                return False
        except Exception as e:
            print(f"WARNING: {service_name} health check failed: {e}")
            return False
    
    def start_all_services(self):
        """Start all KAIRA services"""
        print("KAIRA Service Launcher")
        print("=" * 50)
        
        # Service definitions
        services = [
            ("stt_service.py", "STT Service", 8001),
            ("simple_tts_service.py", "TTS Service", 8004),
            ("llm_service.py", "LLM Service", 8003)
        ]
        
        # Start each service
        for script, name, port in services:
            process = self.start_service(script, name, port)
            if process:
                self.processes.append((process, name, port))
            else:
                print(f"ERROR: Failed to start {name}. Exiting...")
                self.cleanup()
                return False
        
        print("\nWaiting for services to initialize...")
        time.sleep(5)
        
        # Health check all services
        print("\nPerforming health checks...")
        all_healthy = True
        for process, name, port in self.processes:
            if not self.check_service_health(port, name):
                all_healthy = False
        
        if all_healthy:
            print("\nSUCCESS: All services are healthy and ready!")
            print("\nYou can now run: python speaking_face.py")
            print("\nServices running:")
            for _, name, port in self.processes:
                print(f"  • {name}: http://localhost:{port}")
            return True
        else:
            print("\nERROR: Some services failed health checks")
            self.cleanup()
            return False
    
    def monitor_services(self):
        """Monitor running services"""
        try:
            while self.running:
                time.sleep(10)  # Check every 10 seconds
                
                for process, name, port in self.processes:
                    if process.poll() is not None:
                        print(f"WARNING: {name} has stopped unexpectedly!")
                        
        except KeyboardInterrupt:
            pass
    
    def cleanup(self):
        """Stop all services"""
        print("\nStopping all services...")
        self.running = False
        
        for process, name, port in self.processes:
            try:
                print(f"Stopping {name}...")
                process.terminate()
                
                # Wait up to 5 seconds for graceful shutdown
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    # Force kill if it doesn't stop gracefully
                    process.kill()
                    process.wait()
                    
                print(f"SUCCESS: {name} stopped")
            except Exception as e:
                print(f"Error stopping {name}: {e}")
        
        self.processes.clear()
        print("All services stopped")
    
    def run(self):
        """Run the launcher"""
        try:
            if self.start_all_services():
                # Start monitoring in background
                monitor_thread = threading.Thread(target=self.monitor_services, daemon=True)
                monitor_thread.start()
                
                print("\n" + "=" * 50)
                print("KAIRA Services are running!")
                print("Press Ctrl+C to stop all services")
                print("=" * 50)
                
                # Keep the launcher running
                while self.running:
                    time.sleep(1)
                    
        except KeyboardInterrupt:
            print("\n\nReceived interrupt signal...")
        finally:
            self.cleanup()


def main():
    """Main launcher function"""
    print("KAIRA System Launcher")
    print("This will start all required services for KAIRA")
    print()
    
    # Check if required files exist
    required_files = [
        "stt_service.py",
        "simple_tts_service.py", 
        "llm_service.py",
        "speaking_face.py"
    ]
    
    missing_files = []
    for file in required_files:
        if not Path(file).exists():
            missing_files.append(file)
    
    if missing_files:
        print("ERROR: Missing required files:")
        for file in missing_files:
            print(f"   • {file}")
        print("\nPlease ensure all service files are in the current directory.")
        return
    
    # Check Python packages
    try:
        import requests
        import pygame
        import numpy
        import pyaudio
        import pyttsx3
        import speech_recognition
        import google.genai
        print("SUCCESS: All required Python packages are installed")
    except ImportError as e:
        print(f"ERROR: Missing Python package: {e}")
        print("\nInstall required packages with:")
        print("pip install requests pygame numpy pyaudio pyttsx3 SpeechRecognition google-genai fastapi uvicorn gtts pydub cairosvg pillow")
        return
    
    # Start the launcher
    launcher = KAIRALauncher()
    
    # Handle cleanup on signals
    def signal_handler(signum, frame):
        launcher.cleanup()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    launcher.run()


if __name__ == "__main__":
    main()