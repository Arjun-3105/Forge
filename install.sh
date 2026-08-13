#!/usr/bin/env bash
# Install Lynx for Ubuntu — deps, venv, gsettings hotkey, optional systemd service
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "==> Installing system dependencies..."
sudo apt-get update -qq
sudo apt-get install -y \
    wl-clipboard \
    zenity \
    ydotool \
    shellcheck \
    libnotify-bin \
    python3-venv \
    python3-gi \
    gir1.2-ayatanaappindicator3-0.1 \
    libgirepository1.0-dev \
    gcc \
    pkg-config

echo "==> Creating Python venv..."
python -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt

if [[ ! -f .env ]]; then
    cp .env.example .env
    echo "Created .env — add your GROQ_API_KEY before running."
fi

mkdir -p assets/keyrings

echo "==> Registering GNOME hotkey (Super+Shift+T)..."
TRIGGER="$SCRIPT_DIR/.venv/bin/python $SCRIPT_DIR/trigger.py"
SCHEMA="org.gnome.settings-daemon.plugins.media-keys"
BINDING_ID="lynx0"
CUSTOM_PATH="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/${BINDING_ID}/"
# Ubuntu 26.04 / modern GNOME: relocatable schema — path after colon, NOT .lynx0 suffix
BINDING_SCHEMA="${SCHEMA}.custom-keybinding:${CUSTOM_PATH}"

EXISTING=$(gsettings get "$SCHEMA" custom-keybindings 2>/dev/null || echo "@as []")
EXISTING="${EXISTING#@as }"
if echo "$EXISTING" | grep -qF "$CUSTOM_PATH"; then
    echo "Hotkey path already registered."
else
    NEW_LIST=$(python3 -c "
import ast, sys
raw = sys.argv[1].strip()
if not raw:
    raw = '[]'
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
echo "Hotkey registered: Super+Shift+T → trigger.py"

echo "==> Installing systemd user service..."
SERVICE_DIR="$HOME/.config/systemd/user"
mkdir -p "$SERVICE_DIR"
sed "s|%h/Desktop/AO/tango-ubuntu|$SCRIPT_DIR|g" systemd/lynx.service > "$SERVICE_DIR/lynx.service"
systemctl --user daemon-reload 2>/dev/null || true

echo "==> Setting up ydotool (uinput)..."
if ! groups "$USER" | grep -q input; then
    sudo usermod -aG input "$USER"
    echo "Added $USER to 'input' group — log out/in for ydotool to work."
fi
# Ubuntu 26.04: user service is ydotool.service (not system ydotoold.service)
if [[ -f /usr/lib/systemd/user/ydotool.service ]]; then
    systemctl --user enable --now ydotool.service 2>/dev/null || true
    echo "Started ydotool via: systemctl --user enable --now ydotool.service"
else
    echo "Start manually in another terminal: ydotoold &"
fi

chmod +x demo.sh repro.sh scripts/*.sh 2>/dev/null || true

cat <<EOF

╔══════════════════════════════════════════════════════════════╗
║  Lynx installed!                                             ║
╚══════════════════════════════════════════════════════════════╝

1. Edit .env and set GROQ_API_KEY
2. (Optional) Cache demo keyring:  bash scripts/cache_demo_keyring.sh
3. Start daemon:
     source .venv/bin/activate && python daemon.py
   Or as a service:
     systemctl --user enable --now lynx
4. Press Super+Shift+T — smart-detects clipboard content
5. Rehearse demo:  bash demo.sh

EOF
