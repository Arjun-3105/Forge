#!/usr/bin/env bash
# Run all AO session CI checks — merge gate before demo/submit
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$SCRIPT_DIR")"
cd "$ROOT"

# Load API key for LLM-backed checks (B–E)
if [[ -f .env ]]; then
    set -a
    # shellcheck disable=SC1091
    source .env
    set +a
fi

# Activate project venv so all python calls pick up instructor, openai, etc.
if [[ -f ".venv/bin/activate" ]]; then
    # shellcheck disable=SC1091
    source .venv/bin/activate
fi

PASS=0
FAIL=0
SKIP=0

run_check() {
    local session="$1"
    local desc="$2"
    local cmd="$3"
    local needs_api="${4:-false}"

    echo ""
    echo "━━━ $session: $desc ━━━"

    if [[ "$needs_api" == "true" && -z "${GROQ_API_KEY:-}" && -z "${GEMINI_API_KEY:-}" ]]; then
        echo "SKIP (no GROQ_API_KEY / GEMINI_API_KEY in .env)"
        SKIP=$((SKIP + 1))
        return
    fi

    if eval "$cmd"; then
        echo "✓ PASS"
        PASS=$((PASS + 1))
    else
        echo "✗ FAIL"
        FAIL=$((FAIL + 1))
    fi
}

echo "Lynx — AO output-validation checks (specs §5)"
echo "=============================================="

# Session A
run_check "Session A" "shellgen — safe parseable commands" \
    "python scripts/validate_shellgen.py" true

# Session B + C
run_check "Session B/C" "explain — error + diffrisk" \
    "python scripts/validate_explain.py" true

# Session D + E
run_check "Session D/E" "transform — csv + flashcards" \
    "python scripts/validate_transform.py" true

# Session F
run_check "Session F" "inject — clipboard round-trip" \
    "python scripts/validate_inject.py" false

# Session G (hand-written)
run_check "Session G" "apt_fix — detection + key parse" \
    "python scripts/validate_apt_fix.py" false

# Session H — commit
run_check "Session H" "commit — Conventional Commit from git diff" \
    "python scripts/validate_commit.py" true

# Session I — journal
run_check "Session I" "journal — systemd log debug" \
    "python scripts/validate_journal.py" true

# Session J — jsonfmt
run_check "Session J" "jsonfmt — format/fix JSON + Python dicts" \
    "python scripts/validate_jsonfmt.py" true

# Session K — rephrase
run_check "Session K" "rephrase — adaptive text rewrite" \
    "python scripts/validate_rephrase.py" true

# Session L — portkill
run_check "Session L" "portkill — parse port + kill process" \
    "python scripts/validate_portkill.py" false

# Session M — explain_code
run_check "Session M" "explain_code — adaptive code explanation" \
    "python scripts/validate_explain_code.py" true

# Session N — websearch
run_check "Session N" "websearch — DuckDuckGo instant answer" \
    "python scripts/validate_websearch.py" true

# Bonus: auto-detection (not a separate AO session but strengthens story)
run_check "Bonus" "detect — clipboard auto-routing" \
    "python scripts/validate_detect.py" false

echo ""
echo "=============================================="
echo "Results: $PASS passed, $FAIL failed, $SKIP skipped"
echo ""

if [[ $FAIL -gt 0 ]]; then
    echo "Fix failures before marking AO sessions Done."
    exit 1
fi

if [[ $SKIP -gt 0 ]]; then
    echo "Warning: LLM checks skipped — set GROQ_API_KEY in .env for full validation."
fi

echo "All runnable checks passed. Ready to record AO Kanban + demo video."
exit 0
