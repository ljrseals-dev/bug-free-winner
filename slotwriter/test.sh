#!/bin/sh
set -eu
cd "$(dirname "$0")"; sh build.sh
T=$(mktemp -d); export AGENTOS_DATA="$T/data"
openssl genpkey -algorithm ed25519 -out "$T/key" 2>/dev/null; openssl pkey -in "$T/key" -pubout -out "$T/pub"
sign() { openssl pkeyutl -sign -inkey "$T/key" -rawin -in "$1" -out "$1.sig"; }
s() { python3 slot.py "$@"; }
has() { s show | grep -q "$1" || { echo "FAIL: wanted $1, got $(s show)"; exit 1; }; }
no() { if "$@" >/dev/null 2>&1; then echo "FAIL: should refuse: $*"; exit 1; fi; }
echo v2 > "$T/img"; sign "$T/img"
# commit: two separate healthy boots
s stage "$T/img" "$T/img.sig" "$T/pub" >/dev/null; has "state=PENDING active=A boot=B"
no s healthy
s boot >/dev/null; s healthy >/dev/null; no s healthy; has PROBATION
s boot >/dev/null; s healthy >/dev/null; has "state=STABLE active=B"
# tampered image is refused
echo evil >> "$T/img"; no s stage "$T/img" "$T/img.sig" "$T/pub"; has "state=STABLE active=B"
[ ! -e "$AGENTOS_DATA/slot-A.img" ]; sign "$T/img"
# three unconfirmed boots, then automatic rollback
s stage "$T/img" "$T/img.sig" "$T/pub" >/dev/null
s boot >/dev/null; s boot >/dev/null; s boot >/dev/null; has PENDING
s boot >/dev/null; has "state=STABLE active=B boot=B"
# power loss during staging is discarded on boot
./nsmark "$AGENTOS_DATA" stage >/dev/null; s boot >/dev/null; has "state=STABLE active=B"
rm -rf "$T"; echo "slot writer tests passed"
