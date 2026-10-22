#!/usr/bin/env bash
# Start KAIRA. Usage: ./start.sh
set -euo pipefail
cd "$(dirname "$0")"

if ! grep -qs '^GEMINI_API_KEY=.' .env; then
  read -rsp "Gemini API key: " key; echo
  echo "GEMINI_API_KEY=$key" > .env
  chmod 600 .env
fi

command -v uv >/dev/null || { echo "Install uv first: https://docs.astral.sh/uv/" >&2; exit 1; }

# Echo cancellation (PipeWire/PulseAudio): removes KAIRA's own voice from the mic, so you can
# interrupt it at normal volume. KAIRA's audio goes through it only while it runs.
# Its automatic gain matters: without it the canceller also mutes your voice while KAIRA talks.
if command -v pactl >/dev/null && pactl load-module module-echo-cancel aec_method=webrtc \
     'aec_args="webrtc.gain_control=true webrtc.noise_suppression=false"' \
     source_name=kaira_aec_source sink_name=kaira_aec_sink >/tmp/kaira_aec_module 2>/dev/null; then
  old_sink=$(pactl get-default-sink); old_source=$(pactl get-default-source)
  restore() {
    pactl set-default-sink "$old_sink"; pactl set-default-source "$old_source"
    pactl unload-module "$(cat /tmp/kaira_aec_module)"
  }
  trap restore EXIT
  pactl set-default-sink kaira_aec_sink
  pactl set-default-source kaira_aec_source
  export KAIRA_BARGE_IN_LEVEL=${KAIRA_BARGE_IN_LEVEL:-500} KAIRA_BARGE_IN_CHUNKS=${KAIRA_BARGE_IN_CHUNKS:-2}
  echo "Echo cancellation on"
fi

uv run main.py
