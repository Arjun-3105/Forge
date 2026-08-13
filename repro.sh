#!/usr/bin/env bash
# Break a real repo GPG key on demand for apt-fix demo — idempotent
set -euo pipefail

DEMO_LIST="/etc/apt/sources.list.d/lynx-demo-broken.list"
DEMO_KEYRING="/etc/apt/keyrings/lynx-demo-broken.gpg"
BACKUP_ROOT="/etc/apt/lynx-repro-backup"
KEY_ID="7EA0A9C3F273FCD8"  # Docker CE repo key (see cache_demo_keyring.sh)
DOCKER_HOST="download.docker.com"
CODENAME=$(lsb_release -cs 2>/dev/null || echo "noble")

usage() {
    cat <<EOF
Usage: bash repro.sh [break|restore]

  break    Simulate missing GPG key for Docker repo (default)
  restore  Undo repro changes from backup

Demo flow:
  bash repro.sh
  # copy apt-get update error (must include NO_PUBKEY line)
  # Lynx hotkey → aptfix
EOF
}

extract_signed_by_paths() {
    local file="$1"
    if [[ "$file" == *.sources ]]; then
        grep -i '^Signed-By:' "$file" 2>/dev/null \
            | sed -E 's/^[Ss]igned-[Bb]y:[[:space:]]*//' \
            | tr -d ' "' || true
    else
        grep -oP 'signed-by=\K[^]\s]+' "$file" 2>/dev/null || true
    fi
}

find_docker_source_files() {
    local f
    shopt -s nullglob
    for f in /etc/apt/sources.list.d/*; do
        if grep -q "$DOCKER_HOST" "$f" 2>/dev/null; then
            echo "$f"
        fi
    done
    shopt -u nullglob
}

backup_keyring() {
    local keyring="$1"
    if [[ -f "$keyring" ]]; then
        sudo mkdir -p "$BACKUP_ROOT/keyrings"
        local dest="$BACKUP_ROOT/keyrings/$(basename "$keyring")"
        if [[ ! -f "$dest" ]]; then
            sudo cp -a "$keyring" "$dest"
        fi
    fi
}

break_keyring() {
    local keyring="$1"
    if [[ -z "$keyring" ]]; then
        return 0
    fi
    backup_keyring "$keyring"
    if [[ -f "$keyring" ]]; then
        sudo rm -f "$keyring"
        echo "  ✓ Removed keyring: $keyring"
    else
        echo "  · Keyring already missing: $keyring"
    fi
}

do_restore() {
    echo "==> Lynx repro: restoring apt keyrings..."
    if [[ ! -d "$BACKUP_ROOT/keyrings" ]]; then
        echo "No backup at $BACKUP_ROOT/keyrings — nothing to restore."
        exit 1
    fi
    sudo mkdir -p /etc/apt/keyrings
    sudo cp -a "$BACKUP_ROOT/keyrings/." /etc/apt/keyrings/
    sudo rm -f "$DEMO_LIST"
    echo "==> Running apt-get update..."
    sudo apt-get update
    echo ""
    echo "✓ Restored keyrings from $BACKUP_ROOT/keyrings"
}

do_break() {
    echo "==> Lynx repro: simulating broken GPG key for $DOCKER_HOST ..."

    sudo mkdir -p /etc/apt/keyrings "$BACKUP_ROOT/keyrings"

    mapfile -t docker_files < <(find_docker_source_files || true)
    keyrings_broken=0

    if ((${#docker_files[@]} > 0)); then
        echo "==> Found existing Docker apt source(s) — breaking those keyrings (no duplicate list)."

        # Stale demo list causes "Conflicting values set for option Signed-By"
        if [[ -f "$DEMO_LIST" ]]; then
            sudo rm -f "$DEMO_LIST"
            echo "  ✓ Removed stale $DEMO_LIST"
        fi

        local src keyring
        for src in "${docker_files[@]}"; do
            echo "  Source: $src"
            while IFS= read -r keyring; do
                [[ -z "$keyring" ]] && continue
                break_keyring "$keyring"
                keyrings_broken=$((keyrings_broken + 1))
            done < <(extract_signed_by_paths "$src")
        done

        if [[ $keyrings_broken -eq 0 ]]; then
            echo "  Warning: no signed-by= path in Docker sources — falling back to docker.gpg"
            break_keyring "/etc/apt/keyrings/docker.gpg"
            keyrings_broken=1
        fi
    else
        echo "==> No Docker source found — creating demo list $DEMO_LIST"
        sudo tee "$DEMO_LIST" > /dev/null <<EOF
deb [signed-by=$DEMO_KEYRING] https://${DOCKER_HOST}/linux/ubuntu $CODENAME stable
EOF
        break_keyring "$DEMO_KEYRING"
        keyrings_broken=1
    fi

    echo ""
    echo "==> Running apt-get update (should fail with NO_PUBKEY or GPG error)..."
    set +e
    OUTPUT=$(sudo apt-get update 2>&1)
    STATUS=$?
    set -e

    echo "$OUTPUT"

    if echo "$OUTPUT" | grep -qi "Conflicting values set for option Signed-By"; then
        echo ""
        echo "✗ Still have conflicting Docker sources. Clean up manually:"
        echo "  grep -rl '$DOCKER_HOST' /etc/apt/sources.list.d/"
        echo "  Keep one file, remove duplicates, then re-run: bash repro.sh"
        exit 1
    fi

    if echo "$OUTPUT" | grep -qi "NO_PUBKEY\|GPG error\|not signed"; then
        echo ""
        echo "✓ Repro ready — copy ALL error output above (must include NO_PUBKEY line)."
        echo "  Then trigger Lynx → aptfix"
        echo "  Or: bash repro.sh 2>&1 | tee /tmp/apt-error.txt"
        echo "      cat /tmp/apt-error.txt | python lynx.py aptfix --stdin"
        echo ""
        echo "  Undo later: bash repro.sh restore"
        exit 0
    fi

    if [[ $STATUS -eq 0 ]]; then
        echo ""
        echo "Warning: apt-get update succeeded (key may be cached elsewhere)."
        echo "Try: bash repro.sh restore && bash repro.sh"
    fi
}

cmd="${1:-break}"
case "$cmd" in
    break|"") do_break ;;
    restore)  do_restore ;;
    -h|--help|help) usage ;;
    *)
        echo "Unknown command: $cmd" >&2
        usage >&2
        exit 1
        ;;
esac
