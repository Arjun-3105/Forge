#!/usr/bin/env bash
# Guided demo rehearsal — run through all 6 features with timing cues (~55s video script)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
SAMPLES="$SCRIPT_DIR/assets/samples"

BOLD='\033[1m'
DIM='\033[2m'
NC='\033[0m'

step() {
    echo ""
    echo -e "${BOLD}━━━ Step $1 ━━━${NC}"
    echo -e "$2"
    echo -e "${DIM}Press Enter when ready…${NC}"
    read -r
}

echo -e "${BOLD}Lynx Demo Rehearsal${NC}"
echo "Pitch: Select anything. Trigger a command. Even fix your broken terminal."
echo "Hotkey: Super+Shift+T"
echo ""
echo "Make sure daemon is running: python daemon.py"
echo ""

step 1 "AO Kanban board (record 12s of screen first — rule 7)"
step 2 "Cold open — say the one-sentence pitch aloud"

step 3 "SHELL: Press Super+Shift+T → shell"
echo "  Type: find files over 100MB modified in the last 7 days"
echo "  Expected: exact find command pasted into terminal"
echo ""
echo "  CLI fallback:"
echo "    python lynx.py shell \"find files over 100MB modified in the last 7 days\""

step 4 "ERROR (state-grounded): Copy sample error, trigger Lynx"
echo "  Sample: $SAMPLES/error_nginx.txt"
echo "  Select all → Ctrl+C → Super+Shift+T → error (or quick-run confirm)"
echo "  Look for: [Grounded: ...] referencing a real system fact"
echo ""
echo "  CLI: cat assets/samples/error_nginx.txt | python lynx.py error --stdin"

step 5 "DIFF RISK: Copy risky sshd diff"
echo "  Sample: $SAMPLES/diff_risky_sshd.txt"
echo "  Expected: ⚠ RISK DETECTED + PermitRootLogin flagged"
echo ""
echo "  CLI: cat assets/samples/diff_risky_sshd.txt | python lynx.py diffrisk --stdin"

step 6 "CSV: Copy messy table"
echo "  Sample: $SAMPLES/messy_table.txt"
echo "  Expected: clean CSV with header row"
echo ""
echo "  CLI: cat assets/samples/messy_table.txt | python lynx.py csv --stdin"

step 7 "FLASHCARDS (student beat — call it out verbally!)"
echo "  Sample: $SAMPLES/lecture_notes.txt"
echo "  Expected: exactly 3 Q/A pairs"
echo ""
echo "  CLI: cat assets/samples/lecture_notes.txt | python lynx.py flashcards --stdin"

step 8 "CLOSER — apt-fix (stop talking after this succeeds)"
echo "  Run: bash repro.sh"
echo "  Copy the NO_PUBKEY error → Super+Shift+T"
echo "  Lynx auto-detects apt error → confirm → fixes → apt-get update succeeds"
echo ""
echo "  Cache keyring for offline demo:"
echo "    bash scripts/cache_demo_keyring.sh"

echo ""
echo -e "${BOLD}Demo complete.${NC} Target: 55–65 seconds total."
