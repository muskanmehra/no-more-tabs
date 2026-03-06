#!/usr/bin/env python3
"""
Claude Chat — Frameless spotlight-style window (PyQt5 / Wayland compatible).
"""

import sys, os, json, datetime, subprocess, shutil, threading
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QLabel, QPushButton, QScrollArea, QFrame, QSizePolicy
)
from PyQt5.QtCore import (
    Qt, QThread, pyqtSignal, QPropertyAnimation,
    QEasingCurve, QPoint, QTimer, QRect
)
from PyQt5.QtGui import (
    QColor, QPalette, QFont, QTextCursor, QIcon,
    QPainter, QLinearGradient, QBrush
)

CLAUDE_BIN   = os.path.expanduser("~/.local/bin/claude")
HISTORY_FILE = os.path.expanduser("~/.config/claude-ask/history.json")
MAX_HISTORY  = 200

# ── Palette ────────────────────────────────────────────────────────────────────
BG          = "#0d0f14"
BG_BAR      = "#090b10"
BG_INPUT    = "#12141b"
BG_MSG_YOU  = "#141828"
BG_MSG_BOT  = "#0f1117"
BORDER      = "#1e2235"
ACCENT      = "#7c3aed"
ACCENT_LT   = "#a78bfa"
TEXT        = "#dde1f0"
TEXT_DIM    = "#3d4461"
TEXT_HINT   = "#4a5270"
C_YOU       = "#818cf8"
C_BOT       = "#34d399"
C_ERR       = "#f87171"
C_TS        = "#2e3451"
C_THINK     = "#4b5563"

W, H        = 740, 580


def find_claude():
    for p in [CLAUDE_BIN, "/usr/local/bin/claude", "/usr/bin/claude"]:
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return shutil.which("claude")


# ── Worker thread ──────────────────────────────────────────────────────────────

class ClaudeWorker(QThread):
    done  = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, claude_bin, prompt):
        super().__init__()
        self.claude_bin = claude_bin
        self.prompt     = prompt

    def run(self):
        env = os.environ.copy()
        env.pop("CLAUDECODE", None)
        try:
            result = subprocess.run(
                [self.claude_bin, "--print", self.prompt],
                capture_output=True, text=True, timeout=60, env=env
            )
            if result.returncode != 0:
                self.error.emit(result.stderr.strip() or "Unknown error")
            else:
                self.done.emit(result.stdout.strip())
        except subprocess.TimeoutExpired:
            self.error.emit("Timed out after 60 seconds.")
        except Exception as e:
            self.error.emit(str(e))


# ── Message bubble ─────────────────────────────────────────────────────────────

class MessageBubble(QFrame):
    def __init__(self, role, text, ts="", parent=None):
        super().__init__(parent)
        self.setObjectName("bubble")

        is_you = role == "user"
        bg     = BG_MSG_YOU if is_you else BG_MSG_BOT
        label  = "you" if is_you else "claude"
        lcolor = C_YOU if is_you else C_BOT

        self.setStyleSheet(f"""
            QFrame#bubble {{
                background: {bg};
                border-left: 2px solid {"#2d3155" if is_you else "#1a3a2a"};
                border-radius: 4px;
                margin: 2px 0px;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(4)

        # Header row
        header = QHBoxLayout()
        header.setSpacing(8)

        name = QLabel(label)
        name.setStyleSheet(f"color: {lcolor}; font-weight: bold; font-size: 9px; font-family: monospace; background: transparent; border: none;")
        header.addWidget(name)

        if ts:
            time_lbl = QLabel(ts)
            time_lbl.setStyleSheet(f"color: {C_TS}; font-size: 8px; font-family: monospace; background: transparent; border: none;")
            header.addWidget(time_lbl)

        header.addStretch()
        layout.addLayout(header)

        # Message text
        msg = QLabel(text)
        msg.setWordWrap(True)
        msg.setTextInteractionFlags(Qt.TextSelectableByMouse)
        msg.setStyleSheet(f"color: {TEXT}; font-size: 10px; font-family: monospace; background: transparent; border: none; line-height: 1.5;")
        msg.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        layout.addWidget(msg)


# ── Title bar ──────────────────────────────────────────────────────────────────

class TitleBar(QWidget):
    close_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(44)
        self.setStyleSheet(f"background: {BG_BAR};")
        self._drag_pos = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 12, 0)
        layout.setSpacing(8)

        icon = QLabel("◈")
        icon.setStyleSheet(f"color: {ACCENT_LT}; font-size: 14px; font-family: monospace; background: transparent;")
        layout.addWidget(icon)

        title = QLabel("Claude")
        title.setStyleSheet(f"color: {TEXT}; font-weight: bold; font-size: 11px; font-family: monospace; background: transparent;")
        layout.addWidget(title)

        hint = QLabel("ctrl+enter  ·  esc close")
        hint.setStyleSheet(f"color: {TEXT_DIM}; font-size: 8px; font-family: monospace; background: transparent;")
        layout.addWidget(hint)

        layout.addStretch()

        self.clear_btn = QPushButton("clear")
        self.clear_btn.setFixedSize(44, 22)
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {TEXT_DIM};
                font-size: 8px;
                font-family: monospace;
                border: 1px solid {BORDER};
                border-radius: 3px;
            }}
            QPushButton:hover {{
                background: #1a1a2e;
                color: {ACCENT_LT};
                border-color: {ACCENT};
            }}
        """)
        layout.addWidget(self.clear_btn)

        close = QPushButton("×")
        close.setFixedSize(28, 28)
        close.setCursor(Qt.PointingHandCursor)
        close.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {TEXT_DIM};
                font-size: 16px;
                border: none;
                border-radius: 14px;
            }}
            QPushButton:hover {{
                background: #2a0a0a;
                color: {C_ERR};
            }}
        """)
        close.clicked.connect(self.close_clicked)
        layout.addWidget(close)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPos() - self.window().frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if e.buttons() == Qt.LeftButton and self._drag_pos:
            self.window().move(e.globalPos() - self._drag_pos)


# ── Main window ────────────────────────────────────────────────────────────────

class ChatWindow(QWidget):
    def __init__(self, claude_bin):
        super().__init__()
        self.claude_bin = claude_bin
        self.history    = []
        self.worker     = None
        self._think_timer = QTimer()
        self._think_timer.timeout.connect(self._tick_thinking)
        self._think_dots  = 0
        self._think_label = None

        self._setup_window()
        self._build_ui()
        self._fade_in()
        self._load_history()

    # ── Window ─────────────────────────────────────────────────────────────────

    def _setup_window(self):
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setFixedSize(W, H)
        self.setStyleSheet(f"QWidget#root {{ background: {BG}; border: 1px solid {BORDER}; }}")
        self.setObjectName("root")

        screen = QApplication.primaryScreen().geometry()
        x = (screen.width()  - W) // 2
        y = (screen.height() - H) // 3
        self.move(x, y)

        self.setWindowOpacity(0.0)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self._fade_out()

    # ── Build UI ───────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)

        # Title bar
        self.bar = TitleBar()
        self.bar.close_clicked.connect(self._fade_out)
        self.bar.clear_btn.clicked.connect(self._clear_history)
        root.addWidget(self.bar)

        # Accent line
        accent_line = QFrame()
        accent_line.setFixedHeight(2)
        accent_line.setStyleSheet(f"background: {ACCENT}; border: none;")
        root.addWidget(accent_line)

        # Scroll area for messages
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet(f"""
            QScrollArea {{ background: {BG}; border: none; }}
            QScrollBar:vertical {{
                background: {BG}; width: 6px; border: none;
            }}
            QScrollBar::handle:vertical {{
                background: {BORDER}; border-radius: 3px; min-height: 20px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)

        self.msg_container = QWidget()
        self.msg_container.setStyleSheet(f"background: {BG};")
        self.msg_layout = QVBoxLayout(self.msg_container)
        self.msg_layout.setContentsMargins(14, 10, 14, 10)
        self.msg_layout.setSpacing(6)
        self.msg_layout.addStretch()

        self.scroll.setWidget(self.msg_container)
        root.addWidget(self.scroll)

        # Separator
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background: {BORDER};")
        root.addWidget(sep)

        # Input area
        input_area = QWidget()
        input_area.setFixedHeight(82)
        input_area.setStyleSheet(f"background: {BG_INPUT};")
        input_row = QHBoxLayout(input_area)
        input_row.setContentsMargins(14, 10, 14, 10)
        input_row.setSpacing(10)

        prompt = QLabel("›")
        prompt.setStyleSheet(f"color: {ACCENT_LT}; font-size: 18px; font-family: monospace; background: transparent;")
        input_row.addWidget(prompt, 0, Qt.AlignVCenter)

        self.input_box = QTextEdit()
        self.input_box.setPlaceholderText("Ask anything…")
        self.input_box.setFixedHeight(58)
        self.input_box.setStyleSheet(f"""
            QTextEdit {{
                background: transparent;
                color: {TEXT};
                font-family: monospace;
                font-size: 10px;
                border: none;
                padding: 4px;
            }}
        """)
        self.input_box.installEventFilter(self)
        input_row.addWidget(self.input_box)

        self.send_btn = QPushButton("send ↵")
        self.send_btn.setFixedSize(72, 32)
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.setStyleSheet(f"""
            QPushButton {{
                background: {ACCENT};
                color: white;
                font-family: monospace;
                font-size: 8px;
                font-weight: bold;
                border: none;
                border-radius: 4px;
            }}
            QPushButton:hover {{ background: {ACCENT_LT}; }}
            QPushButton:disabled {{ background: #2d1f5e; color: #5a4a8a; }}
        """)
        self.send_btn.clicked.connect(self._on_send)
        input_row.addWidget(self.send_btn, 0, Qt.AlignVCenter)

        root.addWidget(input_area)

    def eventFilter(self, obj, event):
        from PyQt5.QtCore import QEvent
        if obj is self.input_box and event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Return and event.modifiers() == Qt.ControlModifier:
                self._on_send()
                return True
        return super().eventFilter(obj, event)

    # ── Fade ───────────────────────────────────────────────────────────────────

    def _fade_in(self):
        self.anim = QPropertyAnimation(self, b"windowOpacity")
        self.anim.setDuration(200)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(0.96)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.start()

    def _fade_out(self):
        self.anim = QPropertyAnimation(self, b"windowOpacity")
        self.anim.setDuration(160)
        self.anim.setStartValue(self.windowOpacity())
        self.anim.setEndValue(0.0)
        self.anim.setEasingCurve(QEasingCurve.InCubic)
        self.anim.finished.connect(self.close)
        self.anim.start()

    # ── Messages ───────────────────────────────────────────────────────────────

    def _add_bubble(self, role, text, ts=""):
        bubble = MessageBubble(role, text, ts)
        self.msg_layout.insertWidget(self.msg_layout.count() - 1, bubble)
        QTimer.singleShot(30, self._scroll_bottom)

    def _add_divider(self, text):
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet(f"color: {TEXT_DIM}; font-size: 8px; font-family: monospace; background: transparent; padding: 6px 0;")
        self.msg_layout.insertWidget(self.msg_layout.count() - 1, lbl)

    def _scroll_bottom(self):
        self.scroll.verticalScrollBar().setValue(
            self.scroll.verticalScrollBar().maximum()
        )

    # ── Thinking animation ─────────────────────────────────────────────────────

    def _start_thinking(self):
        self._think_label = QLabel("·")
        self._think_label.setStyleSheet(f"color: {C_THINK}; font-size: 10px; font-family: monospace; background: transparent; padding: 6px 14px;")
        self.msg_layout.insertWidget(self.msg_layout.count() - 1, self._think_label)
        self._think_dots = 0
        self._think_timer.start(400)
        QTimer.singleShot(30, self._scroll_bottom)

    def _tick_thinking(self):
        self._think_dots = (self._think_dots + 1) % 3
        self._think_label.setText(["·  ", "·· ", "···"][self._think_dots])

    def _stop_thinking(self):
        self._think_timer.stop()
        if self._think_label:
            self._think_label.setParent(None)
            self._think_label = None

    # ── History ────────────────────────────────────────────────────────────────

    def _load_history(self):
        if not os.path.exists(HISTORY_FILE):
            return
        try:
            with open(HISTORY_FILE) as f:
                saved = json.load(f)
            if not saved:
                return
            self.history = saved
            self._add_divider("─── previous conversation ───")
            for msg in saved:
                self._add_bubble(msg["role"], msg["text"], msg.get("ts", ""))
            self._add_divider("─── now ───")
            QTimer.singleShot(100, self._scroll_bottom)
        except Exception:
            pass

    def _save_history(self):
        os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
        with open(HISTORY_FILE, "w") as f:
            json.dump(self.history[-MAX_HISTORY:], f, indent=2)

    def _clear_history(self):
        self.history = []
        if os.path.exists(HISTORY_FILE):
            os.remove(HISTORY_FILE)
        # Remove all message widgets
        while self.msg_layout.count() > 1:
            item = self.msg_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    # ── Send ───────────────────────────────────────────────────────────────────

    def _on_send(self):
        question = self.input_box.toPlainText().strip()
        if not question:
            return
        self.input_box.clear()
        self.send_btn.setEnabled(False)

        ts = datetime.datetime.now().strftime("%H:%M")
        self._add_bubble("user", question, ts)
        self.history.append({"role": "user", "text": question, "ts": ts})
        self._start_thinking()

        # Build prompt with history
        if len(self.history) > 1:
            context = ""
            for msg in self.history[:-1]:
                prefix = "Human" if msg["role"] == "user" else "Assistant"
                context += f"{prefix}: {msg['text']}\n\n"
            prompt = context + f"Human: {question}"
        else:
            prompt = question

        self.worker = ClaudeWorker(self.claude_bin, prompt)
        self.worker.done.connect(self._on_response)
        self.worker.error.connect(self._on_error)
        self.worker.start()

    def _on_response(self, text):
        self._stop_thinking()
        self.history.append({"role": "assistant", "text": text, "ts": ""})
        self._save_history()
        self._add_bubble("assistant", text)
        self.send_btn.setEnabled(True)
        self.input_box.setFocus()

    def _on_error(self, text):
        self._stop_thinking()
        self._add_bubble("error", text)
        self.send_btn.setEnabled(True)


# ── Entry point ────────────────────────────────────────────────────────────────

def main():
    claude_bin = find_claude()
    if not claude_bin:
        print("ERROR: claude CLI not found.", file=sys.stderr)
        sys.exit(1)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    window = ChatWindow(claude_bin)
    window.show()
    window.input_box.setFocus()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
