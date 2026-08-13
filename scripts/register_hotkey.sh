#!/usr/bin/env bash
# Re-register GNOME hotkey only (Ubuntu 26.04+ relocatable schema)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TRIGGER="$SCRIPT_DIR/.venv/bin/python $SCRIPT_DIR/trigger.py"
SCHEMA="org.gnome.settings-daemon.plugins.media-keys"
BINDING_ID="lynx0"
CUSTOM_PATH="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/${BINDING_ID}/"
BINDING_SCHEMA="${SCHEMA}.custom-keybinding:${CUSTOM_PATH}"

EXISTING=$(gsettings get "$SCHEMA" custom-keybindings 2>/dev/null || echo "@as []")
EXISTING="${EXISTING#@as }"
if ! echo "$EXISTING" | grep -qF "$CUSTOM_PATH"; then
    NEW_LIST=$(python3 -c "
import ast, sys
raw = sys.argv[1].strip() or '[]'
existing = ast.literal_eval(raw)
path = sys.argv[2]
if path not in existing:
    existing.append(path)
print(repr(existing))
" "$EXISTING" "$CUSTOM_PATH")
    gsettings set "$SCHEMA" custom-keybindings "$NEW_LIST"
fi

gsettings set "$BINDING_SCHEMA" name "Lynx"
gsettings set "$BINDING_SCHEMA" command "$TRIGGER"
gsettings set "$BINDING_SCHEMA" binding "<Super><Shift>t"

echo "OK: Super+Shift+T → $TRIGGER"
gsettings get "$BINDING_SCHEMA" binding
