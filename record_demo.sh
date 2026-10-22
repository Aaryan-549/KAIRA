#!/usr/bin/env bash
# Record the screen with both voices: yours (mic) and KAIRA's (speakers). Usage, with KAIRA running:
#   ./record_demo.sh [output.mp4]      then Ctrl+C to stop
# With several screens it asks which one; or pick it up front: KAIRA_SCREEN=eDP-1 ./record_demo.sh
set -euo pipefail
out=${1:-kaira-demo-$(date +%Y%m%d-%H%M%S).mp4}

# KAIRA's echo-cancelled mic (so KAIRA isn't recorded twice) if it's running, else the normal mic.
mic=$(pactl list short sources | cut -f2 | grep -m1 '^kaira_aec_source$' || pactl get-default-source)
# Whatever the speakers play. While KAIRA runs, its audio goes to kaira_aec_sink, which plays on the
# speakers, so the speakers' monitor catches it either way.
speakers=$(pactl list short sinks | cut -f2 | grep -m1 -v '^kaira_aec_sink$\|^demo_mix$')

mods=()
cleanup() { for m in "${mods[@]}"; do pactl unload-module "$m" 2>/dev/null || true; done; }
trap cleanup EXIT
mods+=("$(pactl load-module module-null-sink sink_name=demo_mix sink_properties=device.description=KAIRA-demo-mix)")
mods+=("$(pactl load-module module-loopback source="$mic" sink=demo_mix latency_msec=20)")
mods+=("$(pactl load-module module-loopback source="$speakers.monitor" sink=demo_mix latency_msec=20)")

echo "Recording to $out (mic: $mic, speakers: $speakers). Ctrl+C to stop."
wf-recorder ${KAIRA_SCREEN:+-o "$KAIRA_SCREEN"} -a demo_mix.monitor -f "$out" || true
echo "Saved $out"
