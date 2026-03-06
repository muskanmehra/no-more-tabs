#!/usr/bin/env bash
# Setup script for Claude Quick Ask
# Run once: bash setup.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT_PATH="$SCRIPT_DIR/claude_ask.py"
INSTALL_PATH="$HOME/.local/bin/claude-ask"

echo "=== Claude Quick Ask – Setup ==="

# ── 1. System dependencies ─────────────────────────────────────────────────────
echo ""
echo "[1/4] Installing system dependencies..."

sudo apt-get update -qq
sudo apt-get install -y \
    rofi \
    zenity \
    xclip \
    libnotify-bin \
    python3 \
    python3-pip

echo "  Done."

# ── 2. Python package ──────────────────────────────────────────────────────────
echo ""
echo "[2/4] Installing anthropic Python package..."
pip3 install --quiet anthropic
echo "  Done."

# ── 3. Install script ──────────────────────────────────────────────────────────
echo ""
echo "[3/4] Installing claude-ask to $INSTALL_PATH..."
mkdir -p "$HOME/.local/bin"
cp "$SCRIPT_PATH" "$INSTALL_PATH"
chmod +x "$INSTALL_PATH"
echo "  Done."

# ── 4. API key setup ───────────────────────────────────────────────────────────
echo ""
echo "[4/4] API key configuration..."

SHELL_RC=""
if [[ "$SHELL" == *"zsh"* ]]; then
    SHELL_RC="$HOME/.zshrc"
else
    SHELL_RC="$HOME/.bashrc"
fi

if grep -q "ANTHROPIC_API_KEY" "$SHELL_RC" 2>/dev/null; then
    echo "  ANTHROPIC_API_KEY already set in $SHELL_RC — skipping."
else
    echo ""
    read -rp "  Enter your Anthropic API key (or press Enter to skip): " API_KEY
    if [[ -n "$API_KEY" ]]; then
        echo "" >> "$SHELL_RC"
        echo "export ANTHROPIC_API_KEY=\"$API_KEY\"" >> "$SHELL_RC"
        export ANTHROPIC_API_KEY="$API_KEY"
        echo "  Saved to $SHELL_RC."
    else
        echo "  Skipped. Add manually:  export ANTHROPIC_API_KEY=\"sk-ant-...\" to $SHELL_RC"
    fi
fi

# ── Summary ────────────────────────────────────────────────────────────────────
echo ""
echo "=== Setup complete ==="
echo ""
echo "Script installed at: $INSTALL_PATH"
echo ""
echo "To bind to Ctrl+Shift+Space in GNOME:"
echo "  Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts → +"
echo "  Name:    Claude Quick Ask"
echo "  Command: $INSTALL_PATH"
echo "  Shortcut: Ctrl+Shift+Space"
echo ""
echo "Or run the auto-bind script:"
echo "  bash $SCRIPT_DIR/bind_gnome.sh"
echo ""
echo "Test it now:"
echo "  source $SHELL_RC && claude-ask"
