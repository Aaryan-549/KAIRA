import cv2
import dlib
import numpy as np
import base64
import io
import os
from deepface import DeepFace
from fastapi import FastAPI, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from threading import Lock

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -----------------------------
# Shared state for current person
# -----------------------------
current_person_data = {
    "identity": "Unknown",
    "emotion": "Neutral",
    "last_updated": None
}
person_lock = Lock()

# -----------------------------
# Load models and known faces
# -----------------------------
face_detector = dlib.get_frontal_face_detector()
face_encoder = dlib.face_recognition_model_v1("./models/dlib_face_recognition_resnet_model_v1.dat")
shape_predictor = dlib.shape_predictor("./models/shape_predictor_68_face_landmarks.dat")

base_dir = "./images"

def load_people_images(base_dir):
    people = {}
    for person_name in os.listdir(base_dir):
        folder = os.path.join(base_dir, person_name)
        if os.path.isdir(folder):
            image_paths = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(('.jpg', '.png', '.jpeg'))]
            if image_paths:
                people[person_name] = image_paths
    return people

def get_face_descriptor(image_paths):
    descriptors = []
    for path in image_paths:
        img = cv2.imread(path)
        if img is None:
            continue
        faces = face_detector(img, 1)
        if faces:
            shape = shape_predictor(img, faces[0])
            descriptor = np.array(face_encoder.compute_face_descriptor(img, shape))
            descriptors.append(descriptor)
    return np.mean(descriptors, axis=0) if descriptors else None

people = load_people_images(base_dir)
known_faces = {name: get_face_descriptor(paths) for name, paths in people.items() if get_face_descriptor(paths) is not None}
print(f"✅ Loaded {len(known_faces)} known faces")

# -----------------------------
# Utils
# -----------------------------
def update_current_person(identity, emotion):
    """Update the current person data in thread-safe manner"""
    global current_person_data
    with person_lock:
        current_person_data["identity"] = identity
        current_person_data["emotion"] = emotion
        import time
        current_person_data["last_updated"] = time.time()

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

def process_frame(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_detector(gray, 1)
    last_emotion = "Neutral"
    last_identity = "Unknown"

    for face in faces:
        x, y, w, h = face.left(), face.top(), face.width(), face.height()
        x1, y1 = max(x - 20, 0), max(y - 20, 0)
        x2, y2 = min(x + w + 20, frame.shape[1]), min(y + h + 20, frame.shape[0])
        face_region = frame[y1:y2, x1:x2]

        shape = shape_predictor(frame, dlib.rectangle(x, y, x + w, y + h))
        descriptor = np.array(face_encoder.compute_face_descriptor(frame, shape))

        identity, min_distance = "Unknown", 0.6  # Slightly higher threshold
        
        # Check all known faces and find the best match
        for name, stored_desc in known_faces.items():
            distance = np.linalg.norm(stored_desc - descriptor)
            if distance < min_distance:
                min_distance = distance
                identity = name
        
        # Print the result AFTER checking all faces
        if identity != "Unknown":
            print(f"✅ Recognized: {identity} (distance: {min_distance:.4f})")
        else:
            print(f"❌ Unknown face detected (best distance: {min_distance:.4f})")

        last_emotion = detect_emotion(face_region)
        last_identity = identity
        frame = display_recognition(frame, identity, last_emotion, (x, y, w, h))
    
    # Update global state with the last detected person
    if faces:
        update_current_person(last_identity, last_emotion)
    
    return frame


@app.get("/")
def root():
    return {
        "message": "KAIRA Vision Service running",
        "status": "active",
        "description": "Facial recognition and emotion detection service"
    }

@app.get("/current_person")
def get_current_person():
    """
    Returns the currently recognized person and their emotional state
    Used by LLM service to personalize responses
    """
    with person_lock:
        return {
            "identity": current_person_data["identity"],
            "emotion": current_person_data["emotion"],
            "last_updated": current_person_data["last_updated"]
        }

@app.post("/analyze")
async def analyze(file: UploadFile = File(...)):
    """
    Receives a frame, runs recognition + emotion detection,
    and returns the annotated frame as base64.
    Also updates the current person state.
    """
    contents = await file.read()
    np_arr = np.frombuffer(contents, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    processed = process_frame(frame)

    success, buffer = cv2.imencode(".jpg", processed)
    if not success:
        return JSONResponse({"error": "Frame encoding failed"}, status_code=500)

    frame_b64 = base64.b64encode(buffer.tobytes()).decode("utf-8")
    
    # Return frame along with current person info
    with person_lock:
        return JSONResponse({
            "frame": frame_b64,
            "current_person": {
                "identity": current_person_data["identity"],
                "emotion": current_person_data["emotion"]
            }
        })

@app.post("/stream")
async def stream_audio(request: Request):
    audio_data = await request.body()
    # Here you can pass audio_data to your STT engine for live transcription
    # Example: whisper_stream.feed(audio_data)
    print(f"Received {len(audio_data)} bytes of audio")
    return {"ok": True}