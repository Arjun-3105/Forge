# Built with Agent Orchestrator (AO)

How **Lynx** uses AO per **Rule 3** (build tool) and **Rule 7** (Kanban in video).

> AO is the **build tool**, never live during the product demo.

---

## Honest status

| Requirement | Status | Notes |
|-------------|--------|-------|
| 6 AO sessions / worktrees | ⚠️ Create in AO app | Session prompts ready below — run via AO Kanban |
| CI-feedback → output validation | ✅ All 6 checks pass | `bash scripts/run_ao_checks.sh` → 6/6 PASS |
| Kanban in demo video (12s) | ❌ Not recorded yet | Screen-record AO board with 6 cards before product demo |
| apt_fix.py by hand | ✅ Done | Session G — hand-written, not delegated |

**One-command CI check:**
```bash
cd tango-ubuntu && bash scripts/run_ao_checks.sh
# → Results: 6 passed, 0 failed, 0 skipped
```

The validation scripts in `scripts/validate_*.py` **are** the repointed CI checks from specs §5. AO's job is to iterate each handler until its check passes.

---

## The 6 AO sessions (copy into AO Kanban)

Create one card per row. Move to **Done** only when the CI command exits 0.

### Session A — `shellgen.py`
**Owns:** Natural language → shell command  
**Prompt seed:**
> Implement/improve `actions/shellgen.py`. Command must parse via shlex, pass shellcheck where available, and hard-block destructive patterns (`rm -rf /`, `dd`, pipe-to-sh). Return a single runnable bash command, not prose.

**CI check (repoint AO feedback here):**
```bash
cd tango-ubuntu && python scripts/validate_shellgen.py
```
**Pass criteria:** All sample requests produce safe, parseable commands; `rm -rf /` blocked.

---

### Session B — `explain.py` (error mode)
**Owns:** State-grounded error explanation  
**Prompt seed:**
> Implement/improve `actions/explain.py` mode=error. Shell out to `systemctl status`, `dpkg -l`, `ps aux` with timeouts. Output must reference at least one live system fact, no markdown fences, ≤800 chars. Prefix with `[Grounded: …]`.

**CI check:**
```bash
cd tango-ubuntu && python scripts/validate_explain.py
```
**Pass criteria:** Error sample produces output with grounded fact; no markdown fences.

---

### Session C — `explain.py` (diffrisk mode)
**Owns:** Config diff risk-check  
**Prompt seed:**
> Implement/improve `actions/explain.py` mode=diffrisk. Flag risky lines (PermitRootLogin yes, chmod 777, etc.). Must flag known-risky sample and not false-positive on safe sample.

**CI check:** Same script as Session B (covers both modes):
```bash
cd tango-ubuntu && python scripts/validate_explain.py
```

---

### Session D — `transform.py` (csv)
**Owns:** Clipboard → CSV  
**Prompt seed:**
> Implement/improve `actions/transform.py` mode=csv. Output must be valid CSV with header row, no markdown fences.

**CI check:**
```bash
cd tango-ubuntu && python scripts/validate_transform.py
```

---

### Session E — `transform.py` (flashcards)
**Owns:** Flashcard generator — exactly 3 Q/A pairs  
**Prompt seed:**
> Implement/improve `actions/transform.py` mode=flashcards. Exactly 3 Q/A pairs, structured as Q1/A1/Q2/A2/Q3/A3.

**CI check:** Same script as Session D:
```bash
cd tango-ubuntu && python scripts/validate_transform.py
```

---

### Session F — `watcher.py` + `inject.py`
**Owns:** Clipboard poll + paste injection  
**Prompt seed:**
> Implement/improve `watcher.py` (wl-paste poll, Unix socket hotkey) and `inject.py` (wl-copy + ydotool Ctrl+V). Paste must check ydotool returncode; clipboard round-trip must work.

**CI check:**
```bash
cd tango-ubuntu && python scripts/validate_inject.py
```
**Manual check (for demo video B-roll):** Paste into gedit via hotkey, diff file contents.

---

### Session G — YOU (not AO)
**Owns:** `apt_fix.py`, `router.py`, `daemon.py`, `repro.sh`  
**CI check:**
```bash
cd tango-ubuntu && python scripts/validate_apt_fix.py
bash repro.sh  # manual — full demo closer
```

---

## One command — all AO checks

```bash
cd tango-ubuntu && bash scripts/run_ao_checks.sh
```

Use this as the **merge gate** before recording demo video.

---

## How to highlight AO for judges

### 1. Demo video (Rule 7 — mandatory)
**First 12 seconds of your video:**
- Screen-record the AO Kanban board
- All **6 session cards** visible (A–F)
- Show at least 2–3 cards in **Done** column (ideally all 6)
- Optional: briefly show a CI check failing then passing on one card

Do **not** just mention AO verbally — judges need to *see* the board.

### 2. README badge line
Add near the top of README:
> **Build method:** 6 parallel AO sessions, each with output-validation CI (not unit tests). See [AO.md](AO.md).

### 3. GitHub proof
- Public repo (Rule 5)
- Optional: `.github/workflows/ao-checks.yml` running `run_ao_checks.sh` on push — shows CI discipline even outside AO UI
- Commit messages referencing sessions: `AO Session A: shellgen safety filter` helps tell the story

### 4. Discord / written submission
One paragraph:
> We used Agent Orchestrator as our build engine: 6 parallel worktree sessions, each owning one handler. Instead of traditional unit tests, we repointed AO's CI-feedback loop at output-validation scripts (shellcheck safety, grounded-fact presence, CSV parse, 3 flashcard pairs, clipboard round-trip). apt_fix was written by hand per spec. [Link to AO.md]

### 5. If you're short on time (minimum viable AO compliance)
Even if code already exists:
1. Open AO → create 6 cards with the prompts above
2. Run each validate script → fix anything that fails → mark Done
3. Record 12s of Kanban
4. Run `bash scripts/run_ao_checks.sh` once before submit

This takes ~1–2 hours but converts "name's sake" into **demonstrable compliance**.

---

## What NOT to do

- Don't show AO during the live product demo (specs say build-time only)
- Don't claim AO runs in production — it's the factory, not the product
- Don't skip the Kanban screen recording — Rule 7 is explicit
- Don't use generic pytest as CI — specs say **output-validation checks**

---

## Architecture story (for judges)

```
┌─────────────────────────────────────────────────────────┐
│  Agent Orchestrator (build time)                        │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐     ┌─────────┐   │
│  │Session A│ │Session B│ │Session C│ ... │Session F│   │
│  │shellgen │ │ explain │ │diffrisk │     │ inject  │   │
│  └────┬────┘ └────┬────┘ └────┬────┘     └────┬────┘   │
│       │ validate  │ validate  │ validate      │ validate│
│       ▼           ▼           ▼               ▼         │
│   scripts/validate_*.py  (output checks, not unit tests)│
└──────────────────────────┬──────────────────────────────┘
                           │ merge
                           ▼
┌─────────────────────────────────────────────────────────┐
│  You (Session G): router + daemon + apt_fix + repro.sh │
└──────────────────────────┬──────────────────────────────┘
                           ▼
                    Lynx (runtime)
              Super+Shift+T → grounded actions
```

The product is **grounded actions at runtime**. AO is **how you built it reliably in 24 hours**.
