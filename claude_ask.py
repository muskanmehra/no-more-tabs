#!/usr/bin/env python3
"""
Claude Quick Ask - uses the local `claude` CLI (Claude Code).
No API key needed — reuses your existing Claude Code session.
"""

import subprocess
import sys
import os
import shutil
import textwrap

ZENITY_WIDTH  = 650
ZENITY_HEIGHT = 500

def cmd_exists(name):
    return shutil.which(name) is not None

# ── Find claude CLI ────────────────────────────────────────────────────────────

def find_claude():
    # Common install locations
    candidates = [
        os.path.expanduser("~/.local/bin/claude"),
        "/usr/local/bin/claude",
        "/usr/bin/claude",
    ]
    for p in candidates:
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    found = shutil.which("claude")
    if found:
        return found
    show_error("claude CLI not found.\nInstall Claude Code first.")
    sys.exit(1)

# ── Input popup ────────────────────────────────────────────────────────────────

def get_user_input():
    if cmd_exists("zenity"):
        result = subprocess.run(
            ["zenity", "--entry",
             "--title=Claude Quick Ask",
             "--text=Ask Claude:",
             f"--width={ZENITY_WIDTH}"],
            capture_output=True, text=True
        )
        return result.stdout.strip()

    if cmd_exists("rofi"):
        result = subprocess.run(
            ["rofi", "-dmenu", "-p", "Ask Claude:", "-lines", "0", "-width", "60"],
            capture_output=True, text=True
        )
        return result.stdout.strip()

    show_error("Install zenity:\n  sudo apt install zenity")
    sys.exit(1)

# ── Ask Claude via CLI ─────────────────────────────────────────────────────────

def ask_claude(question, claude_bin):
    env = os.environ.copy()
    env.pop("CLAUDECODE", None)  # allow nested invocation
    result = subprocess.run(
        [claude_bin, "--print", question],
        capture_output=True, text=True, timeout=60, env=env
    )
    if result.returncode != 0:
        error = result.stderr.strip() or "Unknown error"
        show_error(f"claude CLI error:\n{error}")
        sys.exit(1)
    return result.stdout.strip()

# ── Clipboard ──────────────────────────────────────────────────────────────────

def copy_to_clipboard(text):
    for cmd in [["wl-copy"], ["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]]:
        if cmd_exists(cmd[0]):
            try:
                subprocess.run(cmd, input=text, text=True, check=True, capture_output=True)
                return True
            except subprocess.CalledProcessError:
                continue
    return False

# ── Output ─────────────────────────────────────────────────────────────────────

def show_notification(title, body):
    if cmd_exists("notify-send"):
        short = textwrap.shorten(body, width=300, placeholder="…")
        subprocess.run(["notify-send", "-t", "6000", title, short], capture_output=True)

def show_response(question, response, copied):
    header = f"Q: {question}\n{'─' * 70}\n\n"
    footer = "\n\n─────────────────────\n[Copied to clipboard]" if copied else ""
    full_text = header + response + footer

    if cmd_exists("zenity"):
        subprocess.run(
            ["zenity", "--text-info",
             "--title=Claude Quick Ask",
             f"--width={ZENITY_WIDTH}",
             f"--height={ZENITY_HEIGHT}",
             "--font=monospace 10"],
            input=full_text, text=True
        )
    else:
        show_notification(f"Claude: {question[:50]}", response)

def show_error(message):
    if cmd_exists("zenity"):
        subprocess.run(
            ["zenity", "--error",
             "--title=Claude Quick Ask – Error",
             f"--text={message}",
             "--width=500"],
            capture_output=True
        )
    else:
        print(f"ERROR: {message}", file=sys.stderr)

# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    claude_bin = find_claude()

    question = get_user_input()
    if not question:
        sys.exit(0)

    show_notification("Claude Quick Ask", "Thinking…")

    try:
        response = ask_claude(question, claude_bin)
    except subprocess.TimeoutExpired:
        show_error("Request timed out after 60 seconds.")
        sys.exit(1)
    except Exception as exc:
        show_error(str(exc))
        sys.exit(1)

    copied = copy_to_clipboard(response)
    show_response(question, response, copied)

if __name__ == "__main__":
    main()
