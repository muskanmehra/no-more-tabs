#!/usr/bin/env bash
# Claude Chat Installer
# Usage: bash install.sh
#
# Installs a spotlight-style Claude chat window triggered by Ctrl+Shift+Space
# Requires: GNOME desktop, Python 3, claude CLI (Claude Code) pre-installed

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── Colors ──────────────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
ok()   { echo -e "${GREEN}  ✓${NC} $*"; }
warn() { echo -e "${YELLOW}  ⚠${NC}  $*"; }
err()  { echo -e "${RED}  ✗${NC} $*"; }

echo ""
echo "  Claude Chat Installer"
echo "  ─────────────────────────────────────────"
echo ""

# ── 1. Preflight checks ─────────────────────────────────────────────────────────
echo "[1/5] Preflight checks..."

# GNOME check
if [[ "${XDG_CURRENT_DESKTOP:-}" != *"GNOME"* ]]; then
    warn "XDG_CURRENT_DESKTOP is '${XDG_CURRENT_DESKTOP:-unset}' — GNOME not detected."
    warn "Keybinding registration may not work. Continuing anyway."
else
    ok "GNOME detected."
fi

# Python 3
if ! command -v python3 &>/dev/null; then
    err "python3 not found. Install it and re-run."
    exit 1
fi
ok "Python $(python3 --version | cut -d' ' -f2) found."

# claude CLI
CLAUDE_BIN=""
for p in "$HOME/.local/bin/claude" "/usr/local/bin/claude" "/usr/bin/claude"; do
    if [[ -f "$p" && -x "$p" ]]; then CLAUDE_BIN="$p"; break; fi
done
if [[ -z "$CLAUDE_BIN" ]]; then
    CLAUDE_BIN="$(command -v claude 2>/dev/null || true)"
fi

if [[ -z "$CLAUDE_BIN" ]]; then
    err "claude CLI not found."
    echo ""
    echo "  Install Claude Code first:"
    echo "    npm install -g @anthropic-ai/claude-code"
    echo "  Then run: claude  (to authenticate)"
    echo ""
    exit 1
fi
ok "claude CLI found at $CLAUDE_BIN."

# ── 2. System packages ──────────────────────────────────────────────────────────
echo ""
echo "[2/5] Installing system packages..."

PKGS=()
command -v zenity   &>/dev/null || PKGS+=(zenity)
command -v notify-send &>/dev/null || PKGS+=(libnotify-bin)

if [[ ${#PKGS[@]} -gt 0 ]]; then
    echo "  Installing: ${PKGS[*]}"
    sudo apt-get install -y "${PKGS[@]}"
    ok "System packages installed."
else
    ok "System packages already present."
fi

# wl-clipboard (Wayland) or xclip (X11)
if ! command -v wl-copy &>/dev/null && ! command -v xclip &>/dev/null; then
    sudo apt-get install -y wl-clipboard 2>/dev/null || sudo apt-get install -y xclip 2>/dev/null || \
        warn "Could not install clipboard tool — clipboard copy won't work."
fi

# ── 3. PyQt5 ────────────────────────────────────────────────────────────────────
echo ""
echo "[3/5] Checking PyQt5..."

if python3 -c "import PyQt5" 2>/dev/null; then
    ok "PyQt5 already installed."
else
    echo "  Installing PyQt5..."
    # Try system package first (faster, avoids pip wheel build)
    if sudo apt-get install -y python3-pyqt5 2>/dev/null; then
        ok "PyQt5 installed via apt."
    else
        pip3 install --user --quiet PyQt5
        ok "PyQt5 installed via pip."
    fi
fi

# ── 4. Install the app ──────────────────────────────────────────────────────────
echo ""
echo "[4/5] Installing claude-chat..."

mkdir -p "$HOME/.local/bin"
cp "$SCRIPT_DIR/claude_chat.py" "$HOME/.local/bin/claude-chat"
chmod +x "$HOME/.local/bin/claude-chat"
ok "Installed to ~/.local/bin/claude-chat"

# Ensure ~/.local/bin is in PATH
if [[ ":$PATH:" != *":$HOME/.local/bin:"* ]]; then
    warn "~/.local/bin is not in your PATH."
    echo "  Add this to your ~/.bashrc or ~/.zshrc:"
    echo '    export PATH="$HOME/.local/bin:$PATH"'
fi

# ── 5. Register GNOME shortcut ──────────────────────────────────────────────────
echo ""
echo "[5/5] Registering Ctrl+Shift+Space shortcut in GNOME..."

if ! command -v gsettings &>/dev/null; then
    warn "gsettings not found — skipping keybinding registration."
    warn "Set it manually: Settings → Keyboard → Custom Shortcuts"
    warn "  Command: $HOME/.local/bin/claude-chat"
else
    SLOT="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/claude-chat/"
    EXISTING=$(gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings 2>/dev/null || echo "@as []")

    if echo "$EXISTING" | grep -q "claude-chat"; then
        ok "Shortcut slot already registered — updating."
    else
        if [[ "$EXISTING" == "@as []" || "$EXISTING" == "[]" ]]; then
            NEW_LIST="['${SLOT}']"
        else
            NEW_LIST="${EXISTING%]}, '${SLOT}']"
        fi
        gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "$NEW_LIST"
    fi

    gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:"${SLOT}" name    'Claude Chat'
    gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:"${SLOT}" command "$HOME/.local/bin/claude-chat"
    gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:"${SLOT}" binding '<Primary><Shift>space'
    ok "Ctrl+Shift+Space → claude-chat"
fi

# ── Done ────────────────────────────────────────────────────────────────────────
echo ""
echo "  ─────────────────────────────────────────"
echo -e "  ${GREEN}All done!${NC}"
echo ""
echo "  Press Ctrl+Shift+Space anywhere to open Claude Chat."
echo "  Inside the window: Ctrl+Enter to send, Esc to close."
echo ""
echo "  To uninstall: bash uninstall.sh"
echo ""
