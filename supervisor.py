#!/usr/bin/env python3
import subprocess
import time
import sys
import atexit
import os

uv_path = "uv"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

print(f"[Manager] Using global 'uv' command.")
print(f"[Manager] Project base directory: {BASE_DIR}")

sequential_services = [
    {
        "name": "Camera Server",
        "cmd": [uv_path, "run", os.path.join(BASE_DIR, "serve_camera.py")],
        "cwd": BASE_DIR,
        "delay": 5
    },
    {
        "name": "Camera Receive",
        "cmd": [uv_path, "run", os.path.join(BASE_DIR, "camera_recv.py")],
        "cwd": BASE_DIR,
        "delay": 3
    },
    {
        "name": "Face Reco CV",
        "cmd": [uv_path, "run", os.path.join(BASE_DIR, "face_reco", "cv.py")],
        "cwd": BASE_DIR,
        "delay": 3
    },
]

parallel_services = [
    {
        "name": "Live API",
        "cmd": [uv_path, "run", os.path.join(BASE_DIR, "liveapi.py")],
        "cwd": BASE_DIR
    },
    {
        "name": "Main UI",
        "cmd": [uv_path, "run", os.path.join(BASE_DIR, "main.py")],
        "cwd": BASE_DIR
    },
]

processes = {}

def start_service(service_config):
    name = service_config["name"]
    cmd = service_config["cmd"]
    cwd = service_config.get("cwd", ".")
    
    script_path = cmd[2]
    if not os.path.exists(script_path):
        print(f"[Manager] ERROR: Script not found for {name} at {script_path}")
        return None

    print(f"[Manager] Starting {name}...")
    try:
        env = os.environ.copy()
        p = subprocess.Popen(
            cmd,
            cwd=cwd,
            env=env,
            stdout=sys.stdout,
            stderr=sys.stderr,
        )
        processes[name] = p
        return p
    except Exception as e:
        print(f"[Manager] Failed to start {name}: {e}")
        return None

def cleanup():
    print("\n[Manager] Stopping all services...")
    all_services = [s["name"] for s in parallel_services] + [s["name"] for s in sequential_services]
    
    for name in reversed(all_services):
        p = processes.get(name)
        if p and p.poll() is None:
            try:
                p.terminate()
                p.wait(timeout=3)
                print(f"[Manager] Terminated {name}.")
            except Exception as e:
                print(f"[Manager] Force-killing {name}...")
                p.kill()
    print("[Manager] All services stopped.")

atexit.register(cleanup)

def main():
    if not os.getenv("VIRTUAL_ENV"):
        print("[Manager] WARNING: No virtual environment is activated.")
        print("Please activate your venv first: source .venv/bin/activate")

    print("--- Starting Sequential Services ---")
    for service in sequential_services:
        if start_service(service) is None:
            print(f"[Manager] FATAL: Failed to start required service {service['name']}. Exiting.")
            sys.exit(1)
        
        delay = service.get("delay", 1)
        print(f"[Manager] Waiting {delay}s for {service['name']} to initialize...")
        time.sleep(delay)

    print("\n--- Starting Parallel Services ---")
    for service in parallel_services:
        start_service(service)

    print("\n[Manager] All services are running. Monitoring for crashes...")

    try:
        while True:
            time.sleep(5)
            
            for service in sequential_services:
                name = service["name"]
                p = processes.get(name)
                if p is None or p.poll() is not None:
                    print(f"[Manager] FATAL: Required service {name} has crashed. Shutting down all services.")
                    sys.exit(1)

            for service in parallel_services:
                name = service["name"]
                p = processes.get(name)
                if p is None or p.poll() is not None:
                    if p:
                        print(f"[Manager] Service {name} crashed (exit code {p.returncode}). Restarting...")
                    else:
                        print(f"[Manager] Service {name} failed to start. Retrying...")
                    
                    start_service(service)

    except KeyboardInterrupt:
        print("\n[Manager] Shutdown signal (Ctrl+C) received.")
        sys.exit(0)

if __name__ == "__main__":
    main()