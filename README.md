# Seals Agent Desktop (Linux)
Needs: Linux, Python 3, bubblewrap, Chromium, and llama.cpp's llama-server with a GGUF model.
Install: `./install.sh` (adds login autostart). Run: `MODEL=model.gguf ./start.sh`; llama-server must be on PATH.
Flow: local model -> syntax check -> your approval -> bubblewrap (no network) -> SHA-256 ledger.
Limits: tested with a fake model only; the sandbox run has not been tested; the ledger is not anchored
externally; bubblewrap is weaker isolation than a virtual machine. Northstar is status only; it does not apply updates.

## Project Canary
`python3 canary.py` checks that the probe detects leaks unsandboxed, then that bubblewrap blocks them.
It runs before every approved run; failure means nothing runs. Each approved run is saved in
`~/.seals-agentos/reproduce/` (code, output, manifest). The canary does not test kernel escapes.

## Slot writer (slotwriter/)
`sh slotwriter/build.sh`, then `python3 slotwriter/slot.py stage IMAGE SIG PUBKEY` (Ed25519), `boot`, `healthy`, `fail`, `show`.
Slots are image files and markers live in the data folder. No bootloader calls this yet, so no real system
is updated. No TUF metadata, so an older signed image is accepted (no rollback-attack protection).
Keep the trusted public key somewhere the updater's user cannot change it.
