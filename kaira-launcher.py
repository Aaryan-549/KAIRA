"""
KAIRA Talking Face System Launcher
Starts all services: STT, LLM, TTS, and React Frontend
"""

import subprocess
import sys
import time
import os
from pathlib import Path
import signal
import atexit

# ANSI color codes for terminal output
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

# Store process references for cleanup
processes = []

def print_header():
    """Print startup banner"""
    print(f"\n{Colors.OKCYAN}{Colors.BOLD}")
    print("=" * 60)
    print("  KAIRA - Knowledge-based Articulated Intelligent Robot")
    print("  Talking Face System Launcher")
    print("=" * 60)
    print(f"{Colors.ENDC}\n")

def check_python_packages():
    """Check if required Python packages are installed"""
    required_packages = [
        'fastapi',
        'uvicorn',
        'speechrecognition',
        'pydub',
        'google-generativeai',
        'gtts',
        'numpy',
        'sentence-transformers'
    ]
    
    print(f"{Colors.OKBLUE}Checking Python dependencies...{Colors.ENDC}")
    missing = []
    
    for package in required_packages:
        try:
            __import__(package.replace('-', '_'))
            print(f"  ✓ {package}")
        except ImportError:
            print(f"  ✗ {package} {Colors.FAIL}(missing){Colors.ENDC}")
            missing.append(package)
    
    if missing:
        print(f"\n{Colors.WARNING}Missing packages detected!{Colors.ENDC}")
        print(f"Install them with: pip install {' '.join(missing)}\n")
        response = input("Continue anyway? (y/n): ")
        if response.lower() != 'y':
            sys.exit(1)
    else:
        print(f"{Colors.OKGREEN}All dependencies installed!{Colors.ENDC}\n")

def check_node_modules():
    """Check if React dependencies are installed"""
    frontend_path = Path("kaira-robot-frontend")
    node_modules = frontend_path / "node_modules"
    
    if not node_modules.exists():
        print(f"{Colors.WARNING}Node modules not found. Installing...{Colors.ENDC}")
        try:
            subprocess.run(
                ["npm", "install"],
                cwd=frontend_path,
                check=True
            )
            print(f"{Colors.OKGREEN}Dependencies installed!{Colors.ENDC}\n")
        except subprocess.CalledProcessError:
            print(f"{Colors.FAIL}Failed to install Node dependencies{Colors.ENDC}")
            sys.exit(1)
    else:
        print(f"{Colors.OKGREEN}React dependencies found!{Colors.ENDC}\n")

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
        time.sleep(2)  # Give service time to start
        
        if process.poll() is None:
            print(f"{Colors.OKGREEN}✓ {name} started successfully{Colors.ENDC}")
            return process
        else:
            print(f"{Colors.FAIL}✗ {name} failed to start{Colors.ENDC}")
            return None
    except Exception as e:
        print(f"{Colors.FAIL}✗ Error starting {name}: {e}{Colors.ENDC}")
        return None

def start_react_app():
    """Start React development server"""
    print(f"{Colors.OKCYAN}Starting React frontend...{Colors.ENDC}")
    frontend_path = Path("kaira-robot-frontend")
    
    try:
        process = subprocess.Popen(
            ["npm", "start"],
            cwd=frontend_path,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            shell=True
        )
        processes.append(process)
        print(f"{Colors.OKGREEN}✓ React app starting (may take 10-30 seconds)...{Colors.ENDC}")
        return process
    except Exception as e:
        print(f"{Colors.FAIL}✗ Error starting React app: {e}{Colors.ENDC}")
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
    """Monitor running services and display status"""
    print(f"\n{Colors.OKGREEN}{Colors.BOLD}All services are running!{Colors.ENDC}")
    print(f"\n{Colors.OKCYAN}Service Status:{Colors.ENDC}")
    print("  • STT Service:      http://localhost:8001")
    print("  • LLM Service:      http://localhost:8003")
    print("  • TTS Service:      http://localhost:8004")
    print("  • React Frontend:   http://localhost:3000")
    print(f"\n{Colors.WARNING}Press Ctrl+C to stop all services{Colors.ENDC}\n")
    
    try:
        while True:
            time.sleep(1)
            # Check if any process has died
            for i, process in enumerate(processes):
                if process.poll() is not None:
                    print(f"{Colors.FAIL}Warning: A service has stopped unexpectedly{Colors.ENDC}")
    except KeyboardInterrupt:
        print(f"\n{Colors.OKCYAN}Interrupt received{Colors.ENDC}")

def main():
    """Main launcher function"""
    # Register cleanup handler
    atexit.register(cleanup)
    signal.signal(signal.SIGINT, lambda s, f: sys.exit(0))
    signal.signal(signal.SIGTERM, lambda s, f: sys.exit(0))
    
    print_header()
    
    # Check dependencies
    check_python_packages()
    check_node_modules()
    
    # Start services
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
    
    # Start React app
    print()
    react_process = start_react_app()
    if react_process is None:
        print(f"{Colors.FAIL}Failed to start React app. Aborting.{Colors.ENDC}")
        cleanup()
        sys.exit(1)
    
    # Wait a bit for React to start
    print(f"\n{Colors.OKCYAN}Waiting for React to compile...{Colors.ENDC}")
    time.sleep(10)
    
    # Monitor services
    monitor_services()

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n{Colors.FAIL}Fatal error: {e}{Colors.ENDC}")
        cleanup()
        sys.exit(1)