#!/bin/sh
# Debian/Ubuntu installer. Run as your normal user from this folder.
set -eu
cd "$(dirname "$0")"
sudo apt-get update
sudo apt-get install -y python3 bubblewrap build-essential openssl
command -v chromium >/dev/null || command -v chromium-browser >/dev/null || sudo apt-get install -y chromium || sudo apt-get install -y chromium-browser
make -C northstar build/northstar
python3 test.py
python3 test_canary.py
python3 canary.py
sh slotwriter/test.sh
mkdir -p "$HOME/.config/autostart"
printf '[Desktop Entry]\nType=Application\nName=Seals Agent Desktop\nExec="%s/start.sh"\n' "$PWD" > "$HOME/.config/autostart/seals-agentos.desktop"
echo "Installed. Start with: MODEL=/path/to/model.gguf ./start.sh"
