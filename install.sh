#!/usr/bin/env bash
# Palia-Link AI — Setup Script
# Tested on: Ubuntu 22.04+ / macOS 14+
set -euo pipefail

echo "🔗 Palia-Link AI Installer"
echo "=========================="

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
VENV_DIR=".venv"
if [ ! -d "$VENV_DIR" ]; then
    echo "📦 Creating virtual environment..."
    $PYTHON -m venv "$VENV_DIR"
fi
source "$VENV_DIR/bin/activate"

# ── Install dependencies ────────────────────────────────
echo "📥 Installing dependencies (this may take a few minutes)..."
pip install --upgrade pip -q
pip install -r requirements.txt -q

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

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ Setup complete!"
echo ""
echo "To run:"
echo "  source .venv/bin/activate"
echo "  python main.py"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
