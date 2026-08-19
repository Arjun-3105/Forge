# Lynx — Grounded Linux System Action Engine & Voice Assistant

> **"Select text, use a hotkey, or speak a command — Lynx grounded system actions execute safely on Linux."**

Lynx is an intelligent, context-aware system automation engine built for **Ubuntu (Wayland / GNOME)**. It bridges your desktop clipboard, hotkeys, and voice commands with live system facts to execute real, deterministic Linux operations — from state-grounded error troubleshooting and GPG key repairs to safe shell command generation and hands-free text injection into active windows.

---

## 🌟 Key Features

### 🎙️ Hands-Free Voice Assistant & Wake-Word Engine
- **Push-to-Talk (`Super+Alt+V`)**: Press a shortcut to capture spoken commands via `arecord`, transcribe with high-accuracy cloud models (Groq Whisper / Gemini STT), and inject or execute results immediately.
- **Background Wake-Word Listener**: Zero-hogging background listener for `"Hey Lynx"` or `"Hey Google"` wake words. Speech is automatically processed and routed without manual intervention.

### 🛡️ Grounded Error Diagnostics & APT Fixer
- **Live System Fact Inspection**: Unlike general-purpose LLMs that guess solutions, Lynx inspects live Linux system states (`systemctl`, `dpkg`, `ps aux`, `ss`) before diagnosing error logs or terminal outputs.
- **Deterministic APT / GPG Repair**: Automatically detects broken PPAs and missing GPG repository keys, fetches keyrings, and runs `apt update` safely with **zero LLM hallucinations**.

### 💻 Natural Language to Shell Commands
- **Safe Command Synthesis**: Translates plain text requests into precise bash commands.
- **Deterministic Safety Gating**: Strict safety checks block dangerous operations (such as `rm -rf /` or destructive root commands) and prompt for desktop confirmation before execution.

### 🖼️ Multimodal Vision OCR (Wayland Native)
- **Clipboard & Screenshot Text Extraction**: Powered by Gemini 1.5 Flash Vision, Lynx extracts clean code, terminal output, or text straight from Wayland screenshots in your clipboard.

### 🎯 Wayland In-Place Text Selection & Injection
- **Universal Input Injection**: Built natively for Wayland and GNOME desktop environments using `ydotool` and `wl-clipboard` for seamless selection reading and instant typing into any focused text field or editor.

### 🎨 Interactive Command Palette & Auto-Routing
- **GTK Command Palette (`Super+Shift+T`)**: A clean floating HUD to select from built-in actions or enter custom natural language queries.
- **Smart Auto-Detection**: Analyzes clipboard content on hotkey press and highlights the single best action with confidence scoring.

### ⚙️ System & Productivity Action Suite
- **Systemd Journal Inspector (`journal`)**: Parses `journalctl` logs for failing systemd services, isolates root causes, and proposes remediation steps.
- **Port Manager & Process Termination (`portkill`)**: Quickly identifies and kills rogue processes listening on specified ports (e.g. `:8080`, `:3000`).
- **Code & Diff Risk Analyzer (`explaincode` / `diffrisk`)**: Breaks down complex code snippets and flags high-risk configuration changes (e.g. insecure SSH flags like `PermitRootLogin`).
- **Data Transformation Utilities**:
  - **JSON Cleaner (`json`)**: Pretty-prints, fixes broken JSON syntax, or converts Python dicts to valid JSON.
  - **CSV Generator (`csv`)**: Transforms unstructured text or raw table data into structured CSV format.
  - **Flashcard Synthesizer (`flashcards`)**: Converts text selections into structured study Q&A pairs.
- **Text Rephraser (`rephrase`)**: Rewrite selected text according to custom instructions while keeping tone and context.
- **Conventional Commit Generator (`commit`)**: Generates crisp, standard conventional commit messages from git diffs.
- **DuckDuckGo Web Search (`search`)**: Fetch concise instant answers directly from your current selection or prompt.
- **Clipboard History & Wipe (`cliphistory` / `clipclear`)**: Persistent clipboard history browser with one-click restore and secure data wiping.

---

## 🏗️ Architecture: LLM Proposes, Determinism Gates

Lynx combines LLM broad knowledge with rigid system-level guardrails:

```
[ Input (Hotkey / Voice / Clipboard / Stdin) ]
                   │
                   ▼
       [ Auto-Detection Engine ]
                   │
                   ▼
     ┌───────────────────────────┐
     │ 1. LLM Proposes Action   │ (Generates shell command / diagnosis)
     └─────────────┬─────────────┘
                   │
                   ▼
     ┌───────────────────────────┐
     │ 2. Deterministic Gate     │ (Safety filters, risk checks, syntax validation)
     └─────────────┬─────────────┘
                   │
                   ▼
     ┌───────────────────────────┐
     │ 3. Live System Check      │ (Cites live systemctl/dpkg state, verifies APT)
     └─────────────┬─────────────┘
                   │
                   ▼
[ Output / Desktop Confirmation / Injection via ydotool ]
```

1. **LLM Proposes**: Generates shell scripts, translates voice commands, or synthesizes explanations.
2. **Deterministic Gate**: Enforces safety policies (blocking dangerous commands like `rm -rf`), parses formats, and validates outputs.
3. **Live System Verification**: Reads runtime facts (`systemctl status`, `dpkg -l`, `ss -tulpn`) before returning results.

---

## 🚀 Quick Start

### 1. Prerequisites
- **OS**: Ubuntu 22.04+ (Wayland or X11)
- **Python**: Python 3.10+
- **System Dependencies**: `wl-clipboard`, `ydotool`, `arecord`, `libpulse-dev` / `portaudio`

### 2. Installation

Clone the repository and run the setup script:

```bash
git clone https://github.com/your-username/lynx.git
cd lynx

chmod +x install.sh demo.sh repro.sh
./install.sh
```

### 3. Environment Configuration

Create a `.env` file in the project root:

```bash
cp .env.example .env
nano .env
```

Add your API credentials:

```env
GROQ_API_KEY=your_groq_api_key_here
GEMINI_API_KEY=your_gemini_api_key_here
```

### 4. Running Lynx

Activate the virtual environment:

```bash
source .venv/bin/activate
```

#### Option A: Full Daemon with "Hey Lynx" Wake-Word Listener
```bash
python lynx.py daemon --with-wakeword
```

#### Option B: Hotkey Daemon Only
```bash
python daemon.py
```

---

## 🖥️ Command Palette & Keyboard Shortcuts

| Hotkey | Action |
|--------|--------|
| **`Super+Shift+T`** | Open GTK Command Palette HUD |
| **`Super+Alt+V`** | Trigger Push-to-Talk Voice Command |

---

## 💻 CLI Usage Examples

Lynx includes a unified CLI (`lynx.py`) for direct command-line execution and terminal pipelines:

```bash
# Generate safe shell commands from natural language
python lynx.py shell "find files over 100MB modified this week"

# Diagnose a system error from stdin
cat server_error.log | python lynx.py error

# Run automatic APT fix for broken GPG keys or missing PPAs
python lynx.py aptfix

# Extract text/code from screenshot in clipboard (Gemini Vision)
python lynx.py ocr

# Rephrase selected text with custom instructions
python lynx.py rephrase "make this formal and concise"

# Push-to-talk voice command input
python lynx.py voice --provider groq

# Start background wake-word listener loop standalone
python lynx.py wakeword
```

---

## 🛠️ Background Service Setup (Autostart)

To run Lynx automatically on system startup, install the user systemd service:

```bash
mkdir -p ~/.config/systemd/user/
cp systemd/lynx.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now lynx.service
```

---

## 📄 License

Distributed under the MIT License. See [LICENSE](LICENSE) for more information.
