# Lynx for Ubuntu — Grounded System Action Engine

> **"Select anything. Trigger a grounded system action."**

Lynx is a context-aware productivity engine for Ubuntu (Wayland / GNOME). It turns clipboard selections, hotkeys, and voice commands into grounded actions — not generic LLM text, but actual system commands, state-aware error diagnostics, and deterministic Linux fixes.

Built for the **[Agent Orchestrator (AO)](https://github.com/Untrivial-ai/agent-orchestrator) Hackathon 2026** using 15 parallel agent worker fleets verified by continuous output-validation CI checks.

---

## Built with Agent Orchestrator (AO) 🚀

Lynx was designed and constructed using **[Agent Orchestrator (AO)](https://github.com/Untrivial-ai/agent-orchestrator)** as the build engine. 

Instead of traditional unit tests, AO’s autonomous feedback loop was repointed at a continuous **output-validation CI pipeline** (`scripts/run_ao_checks.sh`). AO supervised worker agents (across OpenCode, Antigravity, and Cursor CLIs) in isolated Git worktrees, autonomously fixing CI failures until all 15 handlers passed.

### The 15 AO Worker Sessions Matrix

| AO Session | Component / Handler | Primary Agent CLI | Output-Validation CI Check | Pass Criteria |
|------------|---------------------|-------------------|----------------------------|---------------|
| **Session A** | `actions/shellgen.py` | OpenCode CLI | `validate_shellgen.py` | Safe runnable command, `rm -rf /` blocked |
| **Session B** | `actions/explain.py` (error) | Antigravity CLI | `validate_explain.py` | Cites live `systemctl`/`dpkg` state, `[Grounded: …]` |
| **Session C** | `actions/explain.py` (diffrisk) | Cursor CLI | `validate_explain.py` | Flags `PermitRootLogin`, zero false-positives |
| **Session D** | `actions/transform.py` (csv) | OpenCode CLI | `validate_transform.py` | Valid CSV output with header row |
| **Session E** | `actions/transform.py` (flashcards) | Antigravity CLI | `validate_transform.py` | Exactly 3 structured Q/A pairs |
| **Session F** | `watcher.py` + `inject.py` | Cursor CLI | `validate_inject.py` | Clipboard round-trip & `ydotool` injection |
| **Session G** | `actions/apt_fix.py` | Hand-written | `validate_apt_fix.py` | **Zero LLM**, GPG key parse & `apt update` verify |
| **Session H** | `actions/commit.py` | OpenCode CLI | `validate_commit.py` | Conventional Commit format, 1–2 lines max |
| **Session I** | `actions/journal.py` | Antigravity CLI | `validate_journal.py` | `journalctl` root cause & systemd fix command |
| **Session J** | `actions/jsonfmt.py` | Cursor CLI | `validate_jsonfmt.py` | Valid indented JSON for broken JSON & Python dicts |
| **Session K** | `actions/rephrase.py` | OpenCode CLI | `validate_rephrase.py` | Adaptive text rewrite, preserves tone |
| **Session L** | `actions/portkill.py` | Antigravity CLI | `validate_portkill.py` | Parses port, `ss`/`lsof` check & process termination |
| **Session M** | `actions/explain_code.py` | Cursor CLI | `validate_explain_code.py` | Adaptive breakdown (concise for short, detailed for long) |
| **Session N** | `actions/websearch.py` | OpenCode CLI | `validate_websearch.py` | DuckDuckGo instant answer, ≤600 chars |
| **Session O** | `actions/ocr.py` | Antigravity CLI | `validate_ocr.py` | Gemini 1.5 Flash Vision OCR on Wayland PNG bytes |
| **Session P** | `voice.py` | Cursor CLI | `validate_voice.py` | Push-to-Talk audio transcription (`arecord` + Gemini) |

> 📌 **Full AO Build Specs & Architecture**: See [AO.md](AO.md) for details on how AO supervised the parallel build.

---

## Key Capabilities

1. **System-Grounded Error Analysis**: Inspects live system facts (`systemctl`, `dpkg`, `ps aux`) before explaining errors.
2. **Deterministic APT GPG Fixer**: Auto-detects broken PPAs/missing GPG keys, fetches keyrings, and repairs `apt update` with zero LLM hallucinations.
3. **Natural Language to Shell**: Generates safe, runnable bash commands with built-in safety filters.
4. **Wayland Native**: Solved text injection on Wayland via `ydotool` and `wl-clipboard`.
5. **Multimodal Vision & Voice**: Gemini 1.5 Flash Vision OCR for screenshots + Push-to-Talk voice engine (`Super+Alt+V`).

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
nano .env   # GROQ_API_KEY=... GEMINI_API_KEY=...
source .venv/bin/activate

# Option A: Run hotkey daemon with integrated "Hey Lynx" wake-word listener
python lynx.py daemon --with-wakeword

# Option B: Standard hotkey daemon only (Super+Shift+T)
python daemon.py
```

Press **Super+Shift+T** or say **"Hey Lynx"** $\rightarrow$ Lynx reads your clipboard or spoken prompt, routes the action, executes it, and injects the result hands-free into your active window.

---

## CLI & Voice Commands

```bash
# Natural language shell generator
python lynx.py shell "find files over 100MB modified this week"

# Start Daemon with background "Hey Lynx" listener
python lynx.py daemon --with-wakeword

# Standalone Push-to-Talk Voice Command (arecord -> Gemini STT -> inject)
python lynx.py voice

# Explain error from stdin
cat assets/samples/error_nginx.txt | python lynx.py error
```

---

## License

MIT · Built with [Agent Orchestrator (AO)](https://github.com/Untrivial-ai/agent-orchestrator) for the AO Hackathon 2026.
