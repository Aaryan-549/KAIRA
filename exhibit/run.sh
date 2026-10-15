#!/usr/bin/env bash
# Launch the fair exhibit kiosk. Run from anywhere.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8000}"

BROWSER=""
for candidate in chromium google-chrome-stable google-chrome; do
  if command -v "$candidate" >/dev/null 2>&1; then BROWSER="$candidate"; break; fi
done

if [ -z "$BROWSER" ]; then
  echo "No Chromium/Chrome found. Install chromium, or open http://localhost:$PORT manually." >&2
fi

python3 -m http.server "$PORT" --directory "$DIR" >/dev/null 2>&1 &
SERVER_PID=$!
trap 'kill $SERVER_PID 2>/dev/null || true' EXIT

# Give the server a moment to bind before pointing the browser at it.
for _ in $(seq 1 20); do
  if curl -sf "http://localhost:$PORT/projects.json" >/dev/null 2>&1; then break; fi
  sleep 0.2
done

echo "Exhibit serving at http://localhost:$PORT"

if [ -n "$BROWSER" ]; then
  "$BROWSER" \
    --kiosk \
    --incognito \
    --noerrdialogs \
    --disable-infobars \
    --disable-session-crashed-bubble \
    --disable-features=TranslateUI \
    --autoplay-policy=no-user-gesture-required \
    "http://localhost:$PORT"
else
  wait $SERVER_PID
fi
