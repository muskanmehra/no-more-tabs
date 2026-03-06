# Claude Chat

A spotlight-style Claude chat window for GNOME — press **Ctrl+Shift+Space** from anywhere on your desktop to open it.

Built with Python + PyQt5. Uses the [Claude Code](https://claude.ai/code) CLI under the hood — no API key setup needed.

---

## Prerequisites

- **GNOME** desktop (Ubuntu 20.04+, Fedora 38+, etc.)
- **Python 3.8+**
- **Claude Code CLI** — installed and authenticated:
  ```bash
  npm install -g @anthropic-ai/claude-code
  claude   # follow the login prompt
  ```

---

## Install

```bash
git clone http://gitlab.infoedge.com/no-more-tabs/no-more-tabs.git
cd no-more-tabs
bash install.sh
```

The installer will:
1. Check for GNOME, Python 3, and the `claude` CLI
2. Install system packages (`zenity`, `libnotify-bin`, clipboard tools)
3. Install **PyQt5** (via apt or pip)
4. Copy `claude_chat.py` to `~/.local/bin/claude-chat`
5. Register **Ctrl+Shift+Space** as a GNOME custom shortcut

---

## Usage

| Action | Key |
|---|---|
| Open Claude Chat | `Ctrl+Shift+Space` |
| Send message | `Ctrl+Enter` |
| Close window | `Esc` or `×` button |
| Clear history | `clear` button in title bar |
| Drag window | Click and drag the title bar |

- Conversation history is saved across sessions in `~/.config/claude-ask/history.json`
- History is shown at the top when reopening the window

---

## Uninstall

```bash
bash uninstall.sh
```

Removes the binary and the GNOME keybinding. Optionally removes conversation history.

---

## Files

| File | Purpose |
|---|---|
| `claude_chat.py` | Main PyQt5 GUI app |
| `claude_ask.py` | Simpler single-turn ask (zenity/rofi popup, no persistent window) |
| `claude_ask.sh` | Pure bash fallback using `curl` + Anthropic API directly |
| `install.sh` | Installer |
| `uninstall.sh` | Uninstaller |
| `requirements.txt` | Python dependencies |

---

## Troubleshooting

**Window doesn't appear after pressing the shortcut**
- Check that `~/.local/bin/claude-chat` exists and is executable: `ls -la ~/.local/bin/claude-chat`
- Test it directly: `~/.local/bin/claude-chat`

**"claude CLI not found" error**
- Ensure Claude Code is installed: `which claude`
- If installed via npm, ensure `~/.local/bin` or the npm bin path is in your `$PATH`

**PyQt5 import error**
- Run: `sudo apt install python3-pyqt5` or `pip3 install --user PyQt5`

**Shortcut conflicts with another app**
- Open GNOME Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts
- Find "Claude Chat" and reassign if needed
