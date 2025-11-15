"""
Detect Logitech Webcam Index
Lists all available cameras and identifies the Logitech webcam
"""
import cv2
import sys

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

print("=" * 60)
print("DETECTING CAMERAS")
print("=" * 60)

logitech_index = None
available_cameras = []

# Test camera indices 0-10
for i in range(10):
    cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)  # Use DirectShow on Windows
    if cap.isOpened():
        # Try to get camera name
        ret, frame = cap.read()
        if ret:
            backend = cap.getBackendName()
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

            camera_info = {
                'index': i,
                'backend': backend,
                'resolution': f"{width}x{height}"
            }

            available_cameras.append(camera_info)

            print(f"\nCamera {i}:")
            print(f"   Backend: {backend}")
            print(f"   Resolution: {width}x{height}")

            # Check if this might be the Logitech
            # We'll assume the higher resolution camera is the Logitech
            if logitech_index is None or width > 640:
                logitech_index = i
                print(f"   [OK] Detected as primary camera (likely Logitech)")

        cap.release()

print("\n" + "=" * 60)

if available_cameras:
    print(f"\n[OK] Found {len(available_cameras)} camera(s)")
    print(f"\nRECOMMENDED CAMERA INDEX: {logitech_index}")
    print(f"   (Using highest resolution camera found)")

    # Write to config file
    with open('camera_index.txt', 'w') as f:
        f.write(str(logitech_index))
    print(f"\n[SAVED] Camera index written to camera_index.txt")
else:
    print("\n[ERROR] No cameras detected!")
    print("   Make sure your Logitech webcam is connected")

print("=" * 60)
