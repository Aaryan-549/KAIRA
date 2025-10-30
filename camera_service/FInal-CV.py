import dlib
import cv2
import numpy as np
import os
from deepface import DeepFace

try:
    import pyheif
except ImportError:
    pyheif = None

# -----------------------------
# Models
# -----------------------------
face_detector = dlib.get_frontal_face_detector()
face_encoder = dlib.face_recognition_model_v1("./models/dlib_face_recognition_resnet_model_v1.dat")
shape_predictor = dlib.shape_predictor("./models/shape_predictor_68_face_landmarks.dat")

# Dataset path
base_dir = ".\images"

# -----------------------------
# Utility Functions
# -----------------------------
def load_people_images(base_dir: str) -> dict:
    people = {}
    for person_name in os.listdir(base_dir):
        person_folder = os.path.join(base_dir, person_name)
        if os.path.isdir(person_folder):
            image_paths = [
                os.path.join(person_folder, img)
                for img in os.listdir(person_folder)
                if img.lower().endswith((".jpg", ".jpeg", ".png", ".heic"))
            ]
            if image_paths:
                people[person_name] = image_paths
    return people


def load_image(image_path):
    if not os.path.exists(image_path):
        return None
    _, ext = os.path.splitext(image_path.lower())
    if ext == ".heic" and pyheif:
        try:
            heif_file = pyheif.read(image_path)
            image = np.array(heif_file.data, dtype=np.uint8).reshape(
                (heif_file.height, heif_file.width, 3)
            )
            return cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
        except Exception:
            return None
    return cv2.imread(image_path)


def get_face_descriptor(image_paths):
    descriptors = []
    for image_path in image_paths:
        image = load_image(image_path)
        if image is None:
            continue
        faces = face_detector(image, 1)
        if len(faces) > 0:
            shape = shape_predictor(image, faces[0])
            descriptor = np.array(face_encoder.compute_face_descriptor(image, shape))
            descriptors.append(descriptor)
    return np.mean(descriptors, axis=0) if descriptors else None


print("📂 Loading known faces...")
people = load_people_images(base_dir)
known_faces = {
    name: get_face_descriptor(paths)
    for name, paths in people.items()
    if get_face_descriptor(paths) is not None
}
print(f"✅ Loaded {len(known_faces)} known faces")


def detect_emotion(face_region):
    try:
        if face_region.size == 0:
            return "Neutral"
        analysis = DeepFace.analyze(face_region, actions=["emotion"], enforce_detection=False)
        return analysis[0]["dominant_emotion"]
    except Exception:
        return "Neutral"


def display_recognition(frame, identity, emotion, bbox):
    x, y, w, h = bbox
    color = (0, 255, 0) if identity != "Unknown" else (0, 0, 255)
    label = f"{identity} | {emotion}"
    cv2.putText(frame, label, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
    cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
    return frame

# -----------------------------
# Camera Loop
# -----------------------------
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FPS, 30)  # Try smoother capture

if not cap.isOpened():
    print("❌ Cannot access camera")
    exit()

print("✅ Camera accessed successfully!")

frame_count = 0
EMOTION_INTERVAL = 10  # Only detect emotion every 10 frames
last_emotion = "Neutral"

while True:
    ret, frame = cap.read()
    if not ret:
        break

    # Resize for faster processing (keep a copy for display)
    small_frame = cv2.resize(frame, (640, int(frame.shape[0] * 640 / frame.shape[1])))
    gray = cv2.cvtColor(small_frame, cv2.COLOR_BGR2GRAY)

    if frame_count % 2 == 0:
        faces = face_detector(gray, 1)
        scale_x = frame.shape[1] / small_frame.shape[1]
        scale_y = frame.shape[0] / small_frame.shape[0]

        for face in faces:
            # Rescale back to original frame size
            x, y, w, h = int(face.left() * scale_x), int(face.top() * scale_y), int(face.width() * scale_x), int(face.height() * scale_y)

            x1, y1 = max(x - 20, 0), max(y - 20, 0)
            x2, y2 = min(x + w + 20, frame.shape[1]), min(y + h + 20, frame.shape[0])
            face_region = frame[y1:y2, x1:x2]

            shape = shape_predictor(frame, dlib.rectangle(x, y, x + w, y + h))
            descriptor = np.array(face_encoder.compute_face_descriptor(frame, shape))

            identity, min_distance = "Unknown", 0.5
            for name, stored_desc in known_faces.items():
                distance = np.linalg.norm(stored_desc - descriptor)
                if distance < min_distance:
                    min_distance, identity = distance, name

            if frame_count % EMOTION_INTERVAL == 0:
                last_emotion = detect_emotion(face_region)

            frame = display_recognition(frame, identity, last_emotion, (x, y, w, h))

    cv2.imshow("Face Recognition & Emotion Detection", frame)
    frame_count += 1

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
