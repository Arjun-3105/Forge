# Lynx for Ubuntu — Grounded System Action Engine

> **"Select anything. Trigger a grounded system action."**

Lynx is a context-aware productivity engine for Ubuntu (Wayland / GNOME). It turns clipboard selections and hotkeys into grounded actions — not generic LLM text, but actual system commands, state-aware error diagnostics, and deterministic Linux fixes.

---

## Key Capabilities

1. **System-Grounded Error Analysis**: Inspects live system facts (`systemctl`, `dpkg`, `ps aux`) before explaining errors.
2. **Deterministic APT GPG Fixer**: Auto-detects broken PPAs/missing GPG keys, fetches keyrings, and repairs `apt update` with zero LLM hallucinations.
3. **Natural Language to Shell**: Generates safe, runnable bash commands with built-in safety filters.
4. **Wayland Native**: Solved text injection on Wayland via `ydotool` and `wl-clipboard`.

---

## Overview

Lynx provides a seamless clipboard-driven workflow for Ubuntu developers. Select any text or code snippet, trigger `<Super><Shift>t`, and Lynx inspects local machine context to execute grounded actions immediately.

---

## Architecture: LLM proposes, determinism gates

Lynx does not hardcode everything, and it does not trust the LLM blindly:

1. **LLM proposes** — broad knowledge wins (error patterns, shell commands, diff risks)
2. **Deterministic layer validates before running** — shape checks, no `rm -rf`, diffrisk flags, shell confirmation
3. **Deterministic layer verifies after running** — apt-fix reruns `apt-get update`; explain must cite live `[Grounded: …]` facts

`diffrisk` and `shellgen` safety filters are not garnish — they **are** the safety gate. `apt_fix` is fully deterministic: diagnose → fix → verify.

---

## Quick start

```bash
chmod +x install.sh demo.sh repro.sh
./install.sh
nano .env   # GROQ_API_KEY=... GEMINI_API_KEY=... (Gemini needed for `ocr`)
source .venv/bin/activate
python daemon.py
```

Press **Super+Shift+T** → Lynx reads your clipboard, recommends an action, runs it, injects the result.

---

## The 6 features

| Keyword | Action | Grounded? |
|---------|--------|-----------|
| `shell` | Natural language → exact shell command | Validated + confirmed |
| `error` | Explain error with live system state | `[Grounded: …]` prefix |
| `diffrisk` | Config diff risk-check | Flags risky lines |
| `csv` | Messy text → clean CSV | — |
| `flashcards` | Exactly 3 Q/A pairs | — |
| `aptfix` | Fix apt GPG/PPA | **Zero LLM**, verifies update |
| `ocr` | Screenshot → code/terminal text (Gemini Vision) | — |

---

## Demo video script (lead with proof, not transforms)

1. **AO Kanban** (12s, Rule 7)
2. **Pitch:** *"Select anything. Trigger a command. Even fix your broken terminal."*
3. **Apt-fix closer first in pitch** — paste broken PPA → diagnose → GPG key → `apt-get update` succeeds. **No LLM. Impossible to fake.**
4. **Shell** — natural language → exact command typed into terminal
5. **Error** — point at `[Grounded: nginx.service …]` — *"It checked your actual processes, not a generic answer"*
6. **Diffrisk** — `PermitRootLogin yes` flagged in <1s
7. **CSV + flashcards** (student beat)
8. **Wayland moment** — *"On Mac this is trivial. On Wayland, we route through ydotool."*

---

## CLI

```bash
python lynx.py shell "find files over 100MB modified this week"
python lynx.py daemon
cat assets/samples/error_nginx.txt | python lynx.py error --stdin
```

## Build with AO

See [AO.md](AO.md) — 6 parallel sessions, output-validation CI.

---

MIT · AO Hackathon 2026
