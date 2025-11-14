import cv2

def list_cameras(max_devices=10):
    available_cameras = []
    print("Scanning for available camera devices...\n")
    
    for device_id in range(max_devices):
        cap = cv2.VideoCapture(device_id)
        if cap is None or not cap.isOpened():
            continue
        else:
            available_cameras.append(device_id)
            print(f"✅ Camera found at ID {device_id}")
        cap.release()
    
    if not available_cameras:
        print("❌ No camera devices found.")
    else:
        print("\nAvailable camera IDs:", available_cameras)

if __name__ == "__main__":
    list_cameras(max_devices=10)
