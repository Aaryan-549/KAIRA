"""
KAIRA Pygame System Launcher
Starts all services and Pygame robot face
"""

import subprocess
import sys
import time
import os
from pathlib import Path
import signal
import atexit

# ANSI color codes
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

processes = []

def print_header():
    """Print startup banner"""
    print(f"\n{Colors.OKCYAN}{Colors.BOLD}")
    print("=" * 60)
    print("  KAIRA - Knowledge-based Articulated Intelligent Robot")
    print("  Pygame Face System Launcher")
    print("=" * 60)
    print(f"{Colors.ENDC}\n")

def check_python_packages():
    """Check if required Python packages are installed"""
    required_packages = {
        'fastapi': 'fastapi',
        'uvicorn': 'uvicorn',
        'speechrecognition': 'SpeechRecognition',
        'pydub': 'pydub',
        'google-generativeai': 'google.generativeai',
        'gtts': 'gtts',
        'numpy': 'numpy',
        'sentence-transformers': 'sentence_transformers',
        'pygame': 'pygame',
        'sounddevice': 'sounddevice',
        'soundfile': 'soundfile',
        'scipy': 'scipy',
        'requests': 'requests'
    }
    
    print(f"{Colors.OKBLUE}Checking Python dependencies...{Colors.ENDC}")
    missing = []
    
    for package_name, import_name in required_packages.items():
        try:
            __import__(import_name.replace('-', '_'))
            print(f"  ✓ {package_name}")
        except ImportError:
            print(f"  ✗ {package_name} {Colors.FAIL}(missing){Colors.ENDC}")
            missing.append(package_name)
    
    if missing:
        print(f"\n{Colors.WARNING}Missing packages detected!{Colors.ENDC}")
        print(f"Install them with: pip install {' '.join(missing)}\n")
        response = input("Continue anyway? (y/n): ")
        if response.lower() != 'y':
            sys.exit(1)
    else:
        print(f"{Colors.OKGREEN}All dependencies installed!{Colors.ENDC}\n")

def start_service(name, script, port, color):
    """Start a Python service"""
    print(f"{color}Starting {name} on port {port}...{Colors.ENDC}")
    try:
        process = subprocess.Popen(
            [sys.executable, script],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1
        )
        processes.append(process)
        time.sleep(2)
        
        if process.poll() is None:
            print(f"{Colors.OKGREEN}✓ {name} started successfully{Colors.ENDC}")
            return process
        else:
            print(f"{Colors.FAIL}✗ {name} failed to start{Colors.ENDC}")
            return None
    except Exception as e:
        print(f"{Colors.FAIL}✗ Error starting {name}: {e}{Colors.ENDC}")
        return None

def start_pygame_face():
    """Start Pygame robot face"""
    print(f"{Colors.OKCYAN}Starting Pygame Robot Face...{Colors.ENDC}")
    try:
        process = subprocess.Popen(
            [sys.executable, "kaira_pygame_face.py"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        processes.append(process)
        print(f"{Colors.OKGREEN}✓ Pygame face started{Colors.ENDC}")
        return process
    except Exception as e:
        print(f"{Colors.FAIL}✗ Error starting Pygame face: {e}{Colors.ENDC}")
        return None

def cleanup():
    """Terminate all running processes"""
    print(f"\n{Colors.WARNING}Shutting down all services...{Colors.ENDC}")
    for process in processes:
        try:
            process.terminate()
            process.wait(timeout=5)
        except:
            process.kill()
    print(f"{Colors.OKGREEN}All services stopped{Colors.ENDC}")

def monitor_services():
    """Monitor running services"""
    print(f"\n{Colors.OKGREEN}{Colors.BOLD}All services are running!{Colors.ENDC}")
    print(f"\n{Colors.OKCYAN}Service Status:{Colors.ENDC}")
    print("  • STT Service:      http://localhost:8001")
    print("  • LLM Service:      http://localhost:8003")
    print("  • TTS Service:      http://localhost:8004")
    print("  • Pygame Face:      Active")
    print(f"\n{Colors.OKCYAN}Controls:{Colors.ENDC}")
    print("  • SPACE:  Hold to talk with KAIRA")
    print("  • 1-5:    Change expression")
    print("  • Q:      Quit robot face")
    print(f"\n{Colors.WARNING}Press Ctrl+C to stop all services{Colors.ENDC}\n")
    
    try:
        while True:
            time.sleep(1)
            for i, process in enumerate(processes):
                if process.poll() is not None:
                    print(f"{Colors.FAIL}Warning: A service has stopped{Colors.ENDC}")
                    break
    except KeyboardInterrupt:
        print(f"\n{Colors.OKCYAN}Interrupt received{Colors.ENDC}")

def main():
    """Main launcher function"""
    atexit.register(cleanup)
    signal.signal(signal.SIGINT, lambda s, f: sys.exit(0))
    signal.signal(signal.SIGTERM, lambda s, f: sys.exit(0))
    
    print_header()
    check_python_packages()
    
    print(f"\n{Colors.BOLD}Starting KAIRA Services...{Colors.ENDC}\n")
    
    services = [
        ("STT Service", "stt_service.py", 8001, Colors.OKBLUE),
        ("LLM Service", "llm_service.py", 8003, Colors.OKCYAN),
        ("TTS Service", "simple_tts_service.py", 8004, Colors.OKGREEN),
    ]
    
    for name, script, port, color in services:
        result = start_service(name, script, port, color)
        if result is None:
            print(f"{Colors.FAIL}Failed to start {name}. Aborting.{Colors.ENDC}")
            cleanup()
            sys.exit(1)
    
    print()
    time.sleep(2)
    
    # Start Pygame face
    pygame_process = start_pygame_face()
    if pygame_process is None:
        print(f"{Colors.FAIL}Failed to start Pygame face. Aborting.{Colors.ENDC}")
        cleanup()
        sys.exit(1)
    
    time.sleep(2)
    monitor_services()

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n{Colors.FAIL}Fatal error: {e}{Colors.ENDC}")
        cleanup()
        sys.exit(1)
