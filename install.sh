#!/usr/bin/env bash
# Palia-Link AI — Setup Script
# Tested on: Ubuntu 22.04+ / macOS 14+
set -euo pipefail

echo "🔗 Palia-Link AI Installer"
echo "=========================="

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

# ── Check Python 3.10+ ──────────────────────────────────
PYTHON=""
for cmd in python3.12 python3.11 python3.10 python3; do
    if command -v "$cmd" &>/dev/null; then
        PYTHON="$cmd"
        break
    fi
done

if [ -z "$PYTHON" ]; then
    echo "❌ Python 3.10+ required. Install it first."
    exit 1
fi

PY_VER=$($PYTHON -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
echo "✅ Found Python $PY_VER ($PYTHON)"

# ── Create venv ──────────────────────────────────────────
VENV_DIR="$PROJECT_DIR/.venv"
if [ ! -d "$VENV_DIR" ]; then
    echo "📦 Creating virtual environment..."
    $PYTHON -m venv "$VENV_DIR"
fi
source "$VENV_DIR/bin/activate"

# ── Install dependencies ────────────────────────────────
echo "📥 Installing dependencies (this may take a few minutes)..."
pip install --upgrade pip -q
pip install -r "$PROJECT_DIR/requirements.txt" -q

# ── Verify PaddleOCR ────────────────────────────────────
echo "🔍 Verifying PaddleOCR..."
python -c "from paddleocr import PaddleOCR; print('  ✅ PaddleOCR OK')" 2>/dev/null || {
    echo "  ⚠️  PaddleOCR might need model downloads on first run."
    echo "  Run: python -c 'from paddleocr import PaddleOCR; PaddleOCR(use_angle_cls=False, lang=\"en\")'"
}

# ── Check Ollama ────────────────────────────────────────
echo "🤖 Checking Ollama..."
if command -v ollama &>/dev/null; then
    echo "  ✅ Ollama found"
    if ollama list 2>/dev/null | grep -q "gemma2"; then
        echo "  ✅ gemma2 model available"
    else
        echo "  ⚠️  gemma2 model not found. Pull it with:"
        echo "      ollama pull gemma2:9b"
    fi
else
    echo "  ⚠️  Ollama not found. Install from: https://ollama.ai"
    echo "  Then run: ollama pull gemma2:9b"
fi

# ── ROCm GPU Detection ─────────────────────────────────
echo "🎮 Checking GPU acceleration..."
if [ -d "/opt/rocm" ]; then
    echo "  ✅ ROCm directory found (/opt/rocm)"
    if command -v rocminfo &>/dev/null; then
        GPU_NAME=$(rocminfo 2>/dev/null | grep -m1 "Marketing Name" | sed 's/.*: *//' || echo "")
        if [ -n "$GPU_NAME" ]; then
            echo "  ✅ AMD GPU detected: $GPU_NAME"
        else
            echo "  ⚠️  rocminfo found but no GPU detected."
            echo "      Check: rocminfo"
        fi
    else
        echo "  ⚠️  ROCm installed but 'rocminfo' not in PATH."
        echo "      Try: export PATH=\$PATH:/opt/rocm/bin"
    fi
elif command -v nvidia-smi &>/dev/null; then
    GPU_NAME=$(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1 || echo "")
    if [ -n "$GPU_NAME" ]; then
        echo "  ✅ NVIDIA GPU detected: $GPU_NAME"
    fi
else
    echo "  ℹ️  No GPU acceleration detected (CPU-only mode)."
    echo "      Ollama will still work but may be slower."
fi

# ── Generate run.sh ─────────────────────────────────────
RUN_SCRIPT="$PROJECT_DIR/run.sh"
cat > "$RUN_SCRIPT" <<'RUNEOF'
#!/usr/bin/env bash
# Palia-Link AI — One-click launcher
cd "$(dirname "$0")"
source .venv/bin/activate
python main.py "$@"
RUNEOF
chmod +x "$RUN_SCRIPT"
echo "✅ Created run.sh (one-click launcher)"

# ── Generate .desktop Launcher (Linux only) ─────────────
if [[ "$(uname -s)" == "Linux" ]]; then
    DESKTOP_DIR="${HOME}/.local/share/applications"
    mkdir -p "$DESKTOP_DIR"
    DESKTOP_FILE="$DESKTOP_DIR/PaliaLink.desktop"
    cat > "$DESKTOP_FILE" <<DESKEOF
[Desktop Entry]
Type=Application
Name=Palia-Link AI
Comment=Real-time game chat translator
Exec=${RUN_SCRIPT}
Icon=applications-games
Terminal=false
Categories=Game;Utility;
DESKEOF
    echo "✅ Created desktop launcher: $DESKTOP_FILE"
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ Setup complete!"
echo ""
echo "To run:"
echo "  ./run.sh"
echo "  # or: source .venv/bin/activate && python main.py"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
