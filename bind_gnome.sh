#!/usr/bin/env bash
# Automatically binds claude-ask to Ctrl+Shift+Space in GNOME.
# Works on Ubuntu 20.04+ with GNOME Shell.

set -euo pipefail

INSTALL_PATH="$HOME/.local/bin/claude-ask"
BINDING_PATH="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings"
SLOT="${BINDING_PATH}/claude-quick-ask/"

if ! command -v gsettings &>/dev/null; then
    echo "gsettings not found – are you running GNOME?"
    exit 1
fi

echo "Registering custom shortcut in GNOME..."

# Read existing custom shortcuts and append our slot if not already there
EXISTING=$(gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings)

if echo "$EXISTING" | grep -q "claude-quick-ask"; then
    echo "  Shortcut slot already registered, updating..."
else
    # Append the new slot to the list
    if [[ "$EXISTING" == "@as []" ]] || [[ "$EXISTING" == "[]" ]]; then
        NEW_LIST="['${SLOT}']"
    else
        # Remove trailing ] and append
        NEW_LIST="${EXISTING%]}, '${SLOT}']"
    fi
    gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "$NEW_LIST"
fi

# Set the keybinding properties
gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:"${SLOT}" name    'Claude Quick Ask'
gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:"${SLOT}" command "$INSTALL_PATH"
gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:"${SLOT}" binding '<Primary><Shift>space'

echo ""
echo "Done! Shortcut registered:"
echo "  Ctrl+Shift+Space  →  claude-ask"
echo ""
echo "Test it: press Ctrl+Shift+Space anywhere on the desktop."
