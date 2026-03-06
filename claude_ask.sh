#!/usr/bin/env bash
# claude_ask.sh – Pure-bash fallback using curl (no Python required).
# Requires: curl, jq, rofi (or zenity), xclip, notify-send

set -euo pipefail

MODEL="claude-sonnet-4-6"
MAX_TOKENS=1024

# ── Check API key ──────────────────────────────────────────────────────────────
if [[ -z "${ANTHROPIC_API_KEY:-}" ]]; then
    notify-send -t 5000 "Claude Quick Ask" "ANTHROPIC_API_KEY is not set."
    exit 1
fi

# ── Get input ──────────────────────────────────────────────────────────────────
if command -v rofi &>/dev/null; then
    QUESTION=$(echo "" | rofi -dmenu -p "Ask Claude:" -lines 0 -width 60) || exit 0
elif command -v zenity &>/dev/null; then
    QUESTION=$(zenity --entry --title="Claude Quick Ask" \
                      --text="Ask Claude:" --width=600) || exit 0
else
    echo "Install rofi or zenity." >&2
    exit 1
fi

[[ -z "$QUESTION" ]] && exit 0

# ── Notify "thinking" ─────────────────────────────────────────────────────────
notify-send -t 2000 "Claude Quick Ask" "Thinking…"

# ── Call Claude API via curl ───────────────────────────────────────────────────
PAYLOAD=$(jq -n \
    --arg model   "$MODEL" \
    --argjson max "$MAX_TOKENS" \
    --arg q       "$QUESTION" \
    '{
        model: $model,
        max_tokens: $max,
        system: "You are a concise expert assistant. Answer briefly and clearly.",
        messages: [{ role: "user", content: $q }]
    }')

RESPONSE=$(curl -s https://api.anthropic.com/v1/messages \
    -H "x-api-key: $ANTHROPIC_API_KEY" \
    -H "anthropic-version: 2023-06-01" \
    -H "content-type: application/json" \
    -d "$PAYLOAD")

# Extract text from response
TEXT=$(echo "$RESPONSE" | jq -r '.content[0].text // .error.message // "Unknown error"')

# ── Copy to clipboard ──────────────────────────────────────────────────────────
if command -v xclip &>/dev/null; then
    echo -n "$TEXT" | xclip -selection clipboard
elif command -v wl-copy &>/dev/null; then
    echo -n "$TEXT" | wl-copy
fi

# ── Show response ──────────────────────────────────────────────────────────────
DISPLAY_TEXT="Q: $QUESTION
$(printf '%0.s─' {1..60})
$TEXT

[Response copied to clipboard]"

if command -v zenity &>/dev/null; then
    echo "$DISPLAY_TEXT" | zenity --text-info \
        --title="Claude Quick Ask" \
        --width=600 --height=480 \
        --font="monospace 10"
else
    notify-send -t 15000 "Claude: ${QUESTION:0:60}" "$TEXT"
fi
