"""
Launch camera services (WebRTC server and ZMQ publisher)
Run this BEFORE running demo_ui.py or kaira_ui.py
"""
import subprocess
import time
import sys

print("=" * 70)
print("🎥 Starting Camera Services")
print("=" * 70)

# Start WebRTC camera server
print("\n📡 Starting WebRTC camera server on port 8081...")
p1 = subprocess.Popen([sys.executable, "serve_camera.py"])
time.sleep(3)  # Wait for server to initialize

# Start ZMQ frame publisher
print("📡 Starting ZMQ frame publisher on port 5555...")
p2 = subprocess.Popen([sys.executable, "camera_recv.py"])
time.sleep(2)  # Wait for connection

print("\n" + "=" * 70)
print("✅ Camera services are running!")
print("=" * 70)
print("\n📝 Services:")
print("  • WebRTC Server: http://localhost:8081")
print("  • ZMQ Publisher: tcp://127.0.0.1:5555")
print("\n🚀 You can now run:")
print("  python demo_ui.py")
print("\n⚠️  Press Ctrl+C to stop all services")
print("=" * 70)

try:
    # Keep running
    p1.wait()
    p2.wait()
except KeyboardInterrupt:
    print("\n\n🛑 Stopping camera services...")
    p1.terminate()
    p2.terminate()
    print("✅ Services stopped.")
