#!/usr/bin/env bash
# Pre-cache Docker CE GPG key for offline demo fallback (specs §9)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="$SCRIPT_DIR/../assets/keyrings"
KEY_ID="7EA0A9C3F273FCD8"  # Docker CE repo key (used by repro.sh)

mkdir -p "$OUT_DIR"
TMP=$(mktemp)
DEST="$OUT_DIR/${KEY_ID,,}.gpg"

echo "Fetching key $KEY_ID into bundled keyring…"
gpg --no-default-keyring --keyring "$TMP" \
    --keyserver keyserver.ubuntu.com \
    --recv-keys "$KEY_ID"

cp "$TMP" "$DEST"
rm -f "$TMP"
echo "Saved: $DEST"
echo "apt_fix will use this if keyserver.ubuntu.com is unreachable during demo."
