#!/usr/bin/env bash
# Claude Chat Uninstaller
# Usage: bash uninstall.sh

set -euo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
ok()   { echo -e "${GREEN}  ✓${NC} $*"; }
warn() { echo -e "${YELLOW}  ⚠${NC}  $*"; }

echo ""
echo "  Claude Chat Uninstaller"
echo "  ─────────────────────────────────────────"
echo ""

# ── Remove binary ───────────────────────────────────────────────────────────────
BIN="$HOME/.local/bin/claude-chat"
if [[ -f "$BIN" ]]; then
    rm -f "$BIN"
    ok "Removed $BIN"
else
    warn "$BIN not found — skipping."
fi

# ── Remove GNOME keybinding ─────────────────────────────────────────────────────
if command -v gsettings &>/dev/null; then
    SLOT="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/claude-chat/"
    EXISTING=$(gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings 2>/dev/null || echo "[]")

    if echo "$EXISTING" | grep -q "claude-chat"; then
        # Remove the slot from the list
        NEW_LIST=$(python3 -c "
import sys
val = '''$EXISTING'''.strip()
if val in ('@as []', '[]'):
    print('[]')
    sys.exit()
# strip outer brackets and split
inner = val.strip(\"[]\")
items = [x.strip().strip(\"'\") for x in inner.split(',') if x.strip()]
items = [i for i in items if 'claude-chat' not in i]
if items:
    print('[' + ', '.join(\"'\" + i + \"'\" for i in items) + ']')
else:
    print('[]')
")
        gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "$NEW_LIST"
        ok "Removed GNOME keybinding (Ctrl+Shift+Space)."
    else
        warn "GNOME keybinding not found — skipping."
    fi
fi

# ── Optionally remove history ───────────────────────────────────────────────────
HISTORY="$HOME/.config/claude-ask/history.json"
if [[ -f "$HISTORY" ]]; then
    echo ""
    read -rp "  Remove conversation history ($HISTORY)? [y/N] " ans
    if [[ "${ans,,}" == "y" ]]; then
        rm -f "$HISTORY"
        ok "History removed."
    else
        ok "History kept."
    fi
fi

echo ""
echo "  ─────────────────────────────────────────"
echo -e "  ${GREEN}Uninstall complete.${NC}"
echo ""
