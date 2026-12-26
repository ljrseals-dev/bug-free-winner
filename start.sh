#!/bin/sh
cd "$(dirname "$0")"
PIDS=""
trap 'kill $PIDS 2>/dev/null' EXIT
if [ -n "${MODEL:-}" ]; then llama-server -m "$MODEL" --host 127.0.0.1 --port 8080 & PIDS="$!"; fi
python3 agentos.py & PIDS="$PIDS $!"
sleep 1
B=$(command -v chromium || command -v chromium-browser)
"$B" --app=http://127.0.0.1:8765 --start-fullscreen --user-data-dir="$HOME/.seals-agentos/browser"
