"""Webcam + face recognition, one process.

  PUB :5555  camera_0          frames for the UI camera page and the photo booth
  PUB :5558  current_identity  {"people": [known names], "unknown": n}, sent on change (and every 2s)

Known people: face_reco/images/<Name>/*.jpg|png. Uses OpenCV's YuNet detector and
SFace recogniser, downloaded into face_reco/models on first run.
"""
import json
import os
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np
import zmq

BASE = Path(__file__).parent / "face_reco"
MODELS = {
    "face_detection_yunet_2023mar.onnx": "face_detection_yunet",
    "face_recognition_sface_2021dec.onnx": "face_recognition_sface",
}
MATCH_THRESHOLD = 0.363   # SFace cosine similarity; OpenCV's recommended value
RECOGNISE_EVERY = 5       # frames; recognition is the expensive part
CONFIRM_FRAMES = 3        # consecutive agreeing checks before a person is recognised
LOST_FRAMES = 18          # consecutive "Unknown" checks (~3s) before they count as gone
CAMERA_INDEX = int(os.environ.get("KAIRA_CAMERA", "0"))


def model_path(name):
    path = BASE / "models" / name
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        print(f"Downloading {name}...")
        urllib.request.urlretrieve(
            f"https://github.com/opencv/opencv_zoo/raw/main/models/{MODELS[name]}/{name}", path)
    return str(path)


detector = cv2.FaceDetectorYN.create(model_path("face_detection_yunet_2023mar.onnx"), "", (320, 320), 0.8)
recogniser = cv2.FaceRecognizerSF.create(model_path("face_recognition_sface_2021dec.onnx"), "")


def embed(img, face):
    return recogniser.feature(recogniser.alignCrop(img, face))


def faces_in(img):
    detector.setInputSize((img.shape[1], img.shape[0]))
    return detector.detect(img)[1]


def load_known():
    known = {}
    for person in sorted((BASE / "images").iterdir()):
        feats = []
        for f in person.glob("*"):
            img = cv2.imread(str(f))
            found = faces_in(img) if img is not None else None
            if found is not None:
                feats.append(embed(img, found[0]))
        if feats:
            known[person.name.replace("_", " ")] = np.mean(feats, axis=0)
    print(f"Known faces: {list(known)}")
    return known


def identify(img, known):
    """Return (sorted names of known people in frame, number of unrecognised faces)."""
    found = faces_in(img)
    if found is None:
        return (), 0
    names, unknown = set(), 0
    for face in found:
        feat = embed(img, face)
        best, best_score = None, MATCH_THRESHOLD
        for name, ref in known.items():
            score = recogniser.match(feat, ref, cv2.FaceRecognizerSF_FR_COSINE)
            if score > best_score:
                best, best_score = name, score
        if best:
            names.add(best)
        else:
            unknown += 1
    return tuple(sorted(names)), unknown


def main():
    known = load_known()
    ctx = zmq.Context()
    frames = ctx.socket(zmq.PUB)
    frames.set_hwm(1)
    frames.bind("tcp://127.0.0.1:5555")
    ids = ctx.socket(zmq.PUB)
    ids.bind("tcp://127.0.0.1:5558")

    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    if not cap.isOpened():
        raise SystemExit(f"Could not open camera {CAMERA_INDEX}")

    current, candidate, streak, n, last_pub = ((), 0), ((), 0), 0, 0, 0.0
    while True:
        ok, frame = cap.read()
        if not ok:
            time.sleep(0.1)
            continue
        meta = json.dumps({"dtype": str(frame.dtype), "shape": frame.shape, "send_time": time.time()})
        frames.send_multipart([b"camera_0", meta.encode(), frame.tobytes()])

        n += 1
        if n % RECOGNISE_EVERY:
            continue
        seen = identify(frame, known)
        streak = streak + 1 if seen == candidate else 1
        candidate = seen
        # Someone leaving (fewer faces, or a known person gone) must hold for longer than someone
        # arriving, so a missed detection or a turned head doesn't make people flicker in and out.
        leaving = len(seen[0]) + seen[1] < len(current[0]) + current[1] or not set(current[0]) <= set(seen[0])
        changed = seen != current and streak >= (LOST_FRAMES if leaving else CONFIRM_FRAMES)
        if changed:
            current = seen
            print(f"People: {list(current[0])} + {current[1]} unknown")
        # Re-send periodically so a subscriber that starts late still learns who is there.
        if changed or time.time() - last_pub > 2:
            ids.send_multipart([b"current_identity", json.dumps({"people": list(current[0]), "unknown": current[1]}).encode()])
            last_pub = time.time()


if __name__ == "__main__":
    main()
