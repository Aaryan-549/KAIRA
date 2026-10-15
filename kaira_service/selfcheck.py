"""End-to-end check for the KAIRA voice service.

Run it against a live service:  python3 -m kaira_service.selfcheck
Exits non-zero on failure, so it doubles as a fair-day smoke test.
"""
from __future__ import annotations

import base64
import json
import sys
import time
import urllib.request
import wave
import io

BASE = "http://127.0.0.1:8770"


def get(path: str) -> dict:
    with urllib.request.urlopen(f"{BASE}{path}", timeout=10) as r:
        return json.loads(r.read())


def post_json(path: str, payload: dict, timeout: float = 120) -> dict:
    req = urllib.request.Request(
        f"{BASE}{path}", data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def post_audio(path: str, audio: bytes, timeout: float = 120) -> dict:
    req = urllib.request.Request(
        f"{BASE}{path}", data=audio, headers={"Content-Type": "application/octet-stream"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def main() -> int:
    failures = []

    h = get("/health")
    print(f"health: ready={h['ready']} detail={h['detail']} stt={h.get('stt_device')} llm={h.get('llm_model')}")
    if not h["ready"]:
        print("service not ready — aborting", file=sys.stderr)
        return 1

    # 1. Grounded text question
    t0 = time.time()
    r = post_json("/ask_text", {"question": "What is KAIRA?"})
    print(f"\n[text] {time.time()-t0:.2f}s  grounded={r['grounded']} score={r['top_score']} timings={r['timings']}")
    print(f"  A: {r['answer'][:150]}")
    if not r["grounded"]:
        failures.append("expected 'What is KAIRA?' to retrieve grounded context")
    if not r["answer"]:
        failures.append("empty answer")
    if not r.get("audio"):
        failures.append("no audio returned")
    else:
        wav = base64.b64decode(r["audio"])
        if wav[:4] != b"RIFF":
            failures.append("audio is not a WAV")
        else:
            with wave.open(io.BytesIO(wav)) as w:
                dur = w.getnframes() / float(w.getframerate())
            print(f"  audio: {len(wav)} bytes, {dur:.2f}s")
            if dur < 1.0:
                failures.append(f"audio suspiciously short: {dur:.2f}s")

    # 2. Off-topic must refuse, not improvise
    r2 = post_json("/ask_text", {"question": "How do I bake sourdough bread?"})
    print(f"\n[off-topic] grounded={r2['grounded']} score={r2['top_score']}")
    print(f"  A: {r2['answer'][:150]}")
    # Apostrophe-insensitive: models emit curly quotes freely, and a naive
    # straight-quote check silently reported the wrong result during testing.
    if "don't have that in my notes" not in r2["answer"].replace("’", "'").lower():
        failures.append(f"off-topic question was not refused: {r2['answer'][:80]}")

    # 3. Audio path, if a sample clip is available
    try:
        audio = open(sys.argv[1], "rb").read() if len(sys.argv) > 1 else None
    except OSError:
        audio = None
    if audio:
        t0 = time.time()
        r3 = post_audio("/ask", audio)
        print(f"\n[audio] {time.time()-t0:.2f}s timings={r3['timings']}")
        print(f"  heard: {r3['question'][:100]}")
        print(f"  A: {r3['answer'][:150]}")
        if not r3["question"]:
            failures.append("STT produced no transcript")
    else:
        print("\n[audio] skipped (pass a .wav/.webm path as argv[1] to test)")

    print()
    if failures:
        for f in failures:
            print(f"FAIL: {f}", file=sys.stderr)
        return 1
    print("ALL SELFCHECK PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
