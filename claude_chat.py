#!/usr/bin/env python3
"""
Claude Chat — Frameless spotlight-style window (PyQt5 / Wayland compatible).
"""

import sys, os, json, datetime, subprocess, shutil
try:
    import markdown as _md
    def md_to_html(text):
        return _md.markdown(text, extensions=["fenced_code", "tables", "nl2br"])
except ImportError:
    def md_to_html(text):
        import html
        return "<pre style='white-space:pre-wrap'>" + html.escape(text) + "</pre>"

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QTextBrowser, QLabel, QPushButton,
    QScrollArea, QFrame, QSizePolicy, QAbstractScrollArea
)
from PyQt5.QtCore  import Qt, QThread, pyqtSignal, QPropertyAnimation, QEasingCurve, QTimer, QSizeF, QSize
from PyQt5.QtGui   import QColor, QPalette, QFont

CLAUDE_BIN   = os.path.expanduser("~/.local/bin/claude")
HISTORY_FILE = os.path.expanduser("~/.config/claude-ask/history.json")
MAX_HISTORY  = 200

BG          = "#0d0f14"
BG_BAR      = "#07080d"
BG_INPUT    = "#10121a"
BG_MSG_YOU  = "#131726"
BG_MSG_BOT  = "#0e1016"
BORDER      = "#1e2235"
BORDER_HI   = "#2e3555"
ACCENT      = "#7c3aed"
ACCENT_LT   = "#a78bfa"
ACCENT_DIM  = "#3b1f7a"
TEXT        = "#dde1f0"
TEXT_DIM    = "#4a5270"
TEXT_HINT   = "#3a4060"
C_YOU       = "#818cf8"
C_BOT       = "#34d399"
C_ERR       = "#f87171"
C_TS        = "#2e3860"
C_THINK     = "#5b6480"
C_CODE_BG   = "#13151f"


def find_claude():
    for p in [CLAUDE_BIN, "/usr/local/bin/claude", "/usr/bin/claude"]:
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return shutil.which("claude")


# ── Worker ─────────────────────────────────────────────────────────────────────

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
                capture_output=True, text=True, timeout=120, env=env
            )
            if result.returncode != 0:
                self.error.emit(result.stderr.strip() or "Unknown error")
            else:
                self.done.emit(result.stdout.strip())
        except subprocess.TimeoutExpired:
            self.error.emit("Timed out after 120 s.")
        except Exception as e:
            self.error.emit(str(e))


# ── Auto-sizing markdown view ──────────────────────────────────────────────────

class MarkdownView(QTextBrowser):
    """QTextBrowser that grows to fit its content (no internal scrollbar)."""

    # font-size intentionally omitted from body — set via setDefaultFont() below
    MD_CSS = f"""
        body      {{ color:{TEXT}; font-family:monospace; line-height:1.7; margin:0; padding:0; }}
        p         {{ margin:0 0 10px 0; }}
        code      {{ background:{C_CODE_BG}; color:{ACCENT_LT}; padding:2px 6px; border-radius:4px; font-size:0.9em; }}
        pre       {{ background:{C_CODE_BG}; border-left:3px solid {ACCENT}; padding:12px 16px; border-radius:5px; margin:8px 0; }}
        pre code  {{ background:none; padding:0; font-size:1em; color:#c8d3f5; }}
        h1        {{ color:{ACCENT_LT}; font-size:1.5em; margin:12px 0 6px 0; border-bottom:1px solid {BORDER}; padding-bottom:4px; }}
        h2        {{ color:{ACCENT_LT}; font-size:1.3em; margin:10px 0 4px 0; }}
        h3        {{ color:#94a3b8; font-size:1.1em; margin:8px 0 4px 0; }}
        a         {{ color:{ACCENT_LT}; text-decoration:none; }}
        ul,ol     {{ margin:4px 0 8px 0; padding-left:22px; }}
        li        {{ margin:3px 0; }}
        table     {{ border-collapse:collapse; width:100%; margin:8px 0; }}
        th        {{ background:{C_CODE_BG}; color:{ACCENT_LT}; padding:6px 12px; border:1px solid {BORDER_HI}; text-align:left; }}
        td        {{ padding:5px 12px; border:1px solid {BORDER}; }}
        tr:nth-child(even) td {{ background:#0c0e14; }}
        blockquote{{ border-left:3px solid {C_BOT}; margin:6px 0; padding:4px 12px; color:#9ca3af; background:#0c1410; border-radius:0 4px 4px 0; }}
        hr        {{ border:none; border-top:1px solid {BORDER}; margin:10px 0; }}
        strong    {{ color:#eef0ff; }}
    """

    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.setOpenExternalLinks(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.document().setDocumentMargin(0)

        # This is the ONLY reliable way to set base font size in QTextBrowser
        base_font = QFont("monospace")
        base_font.setPixelSize(20)
        self.setFont(base_font)
        self.document().setDefaultFont(base_font)

        self.setStyleSheet(f"""
            QTextBrowser {{
                background: transparent;
                border: none;
                color: {TEXT};
                selection-background-color: {ACCENT_DIM};
            }}
        """)
        self.setHtml(f"<style>{self.MD_CSS}</style>{md_to_html(text)}")

    def sizeHint(self):
        vw = self.viewport().width()
        if vw < 10:
            vw = 600
        self.document().setPageSize(QSizeF(vw, 1_000_000))
        h = int(self.document().size().height()) + 10
        return QSize(vw, h)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.updateGeometry()


# ── Message bubble ─────────────────────────────────────────────────────────────

class MessageBubble(QFrame):
    def __init__(self, role, text, ts="", parent=None):
        super().__init__(parent)
        self.setObjectName("bubble")

        is_you = role == "user"
        is_err = role == "error"
        bg     = BG_MSG_YOU if is_you else BG_MSG_BOT
        label  = "you" if is_you else ("error" if is_err else "claude")
        lcolor = C_YOU if is_you else (C_ERR if is_err else C_BOT)
        left_c = "#2d3155" if is_you else ("#5a1a1a" if is_err else "#1a3a2a")

        self.setStyleSheet(f"""
            QFrame#bubble {{
                background: {bg};
                border-left: 3px solid {left_c};
                border-radius: 6px;
                margin: 3px 0px;
            }}
        """)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(6)

        # header
        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        name = QLabel(label)
        name.setStyleSheet(f"color:{lcolor}; font-weight:bold; font-size:18px; font-family:monospace; background:transparent; border:none; letter-spacing:1px;")
        hdr.addWidget(name)
        if ts:
            tl = QLabel(ts)
            tl.setStyleSheet(f"color:{C_TS}; font-size:15px; font-family:monospace; background:transparent; border:none;")
            hdr.addWidget(tl)
        hdr.addStretch()
        lay.addLayout(hdr)

        # body
        if is_you or is_err:
            msg = QLabel(text)
            msg.setWordWrap(True)
            msg.setTextInteractionFlags(Qt.TextSelectableByMouse)
            msg.setStyleSheet(f"color:{'#f87171' if is_err else TEXT}; font-size:19px; font-family:monospace; background:transparent; border:none;")
            msg.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
            lay.addWidget(msg)
        else:
            msg = MarkdownView(text)
            lay.addWidget(msg)


# ── Title bar ──────────────────────────────────────────────────────────────────

class TitleBar(QWidget):
    close_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(54)
        self.setStyleSheet(f"background:{BG_BAR};")
        self._drag_pos = None

        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 0, 14, 0)
        lay.setSpacing(10)

        icon = QLabel("◈")
        icon.setStyleSheet(f"color:{ACCENT_LT}; font-size:22px; font-family:monospace; background:transparent;")
        lay.addWidget(icon)

        title = QLabel("Claude")
        title.setStyleSheet(f"color:{TEXT}; font-weight:bold; font-size:20px; font-family:monospace; background:transparent; letter-spacing:2px;")
        lay.addWidget(title)

        hint = QLabel("ctrl+enter  ·  esc")
        hint.setStyleSheet(f"color:{TEXT_HINT}; font-size:14px; font-family:monospace; background:transparent;")
        lay.addWidget(hint)

        lay.addStretch()

        self.clear_btn = QPushButton("clear")
        self.clear_btn.setFixedSize(64, 30)
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.setStyleSheet(f"""
            QPushButton {{ background:transparent; color:{TEXT_DIM}; font-size:14px;
                font-family:monospace; border:1px solid {BORDER}; border-radius:4px; }}
            QPushButton:hover {{ background:{ACCENT_DIM}; color:{ACCENT_LT}; border-color:{ACCENT}; }}
        """)
        lay.addWidget(self.clear_btn)

        close = QPushButton("×")
        close.setFixedSize(36, 36)
        close.setCursor(Qt.PointingHandCursor)
        close.setStyleSheet(f"""
            QPushButton {{ background:transparent; color:{TEXT_DIM}; font-size:22px; border:none; border-radius:18px; }}
            QPushButton:hover {{ background:#3a0c0c; color:{C_ERR}; }}
        """)
        close.clicked.connect(self.close_clicked)
        lay.addWidget(close)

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
        self.claude_bin   = claude_bin
        self.history      = []
        self.worker       = None
        self._think_timer = QTimer()
        self._think_timer.timeout.connect(self._tick_thinking)
        self._think_dots  = 0
        self._think_label = None

        self._setup_window()
        self._build_ui()
        self._fade_in()
        self._load_history()

    def _setup_window(self):
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setObjectName("root")

        screen = QApplication.primaryScreen().availableGeometry()
        w = min(1000, int(screen.width()  * 0.60))
        h = min(820,  int(screen.height() * 0.78))
        self.resize(w, h)
        self.setMinimumSize(600, 400)
        self.move((screen.width() - w) // 2, (screen.height() - h) // 3)
        self.setWindowOpacity(0.0)

        # solid dark background
        pal = self.palette()
        pal.setColor(QPalette.Window, QColor(BG))
        self.setAutoFillBackground(True)
        self.setPalette(pal)
        self.setStyleSheet(f"QWidget#root {{ border: 1px solid {BORDER_HI}; }}")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self._fade_out()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)

        self.bar = TitleBar()
        self.bar.close_clicked.connect(self._fade_out)
        self.bar.clear_btn.clicked.connect(self._clear_history)
        root.addWidget(self.bar)

        accent_line = QFrame()
        accent_line.setFixedHeight(2)
        accent_line.setStyleSheet(f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {ACCENT}, stop:0.5 {ACCENT_LT}, stop:1 {ACCENT}); border:none;")
        root.addWidget(accent_line)

        # ── scroll area ──
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setStyleSheet(f"""
            QScrollArea {{ background:{BG}; border:none; }}
            QScrollBar:vertical {{
                background:{BG}; width:12px; border:none; margin:0;
            }}
            QScrollBar::handle:vertical {{
                background:#7c3aed; border-radius:6px; min-height:40px;
                margin:2px 2px;
            }}
            QScrollBar::handle:vertical:hover  {{ background:{ACCENT_LT}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background:none; }}
        """)

        self.msg_container = QWidget()
        self.msg_container.setAutoFillBackground(True)
        mp = self.msg_container.palette()
        mp.setColor(QPalette.Window, QColor(BG))
        self.msg_container.setPalette(mp)

        self.msg_layout = QVBoxLayout(self.msg_container)
        self.msg_layout.setContentsMargins(16, 14, 16, 14)
        self.msg_layout.setSpacing(8)
        self.msg_layout.addStretch()

        self.scroll.setWidget(self.msg_container)
        root.addWidget(self.scroll, 1)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background:{BORDER_HI};")
        root.addWidget(sep)

        # ── input ──
        input_area = QWidget()
        input_area.setAutoFillBackground(True)
        ip = input_area.palette()
        ip.setColor(QPalette.Window, QColor(BG_INPUT))
        input_area.setPalette(ip)

        input_row = QHBoxLayout(input_area)
        input_row.setContentsMargins(16, 12, 16, 12)
        input_row.setSpacing(12)

        prompt = QLabel("›")
        prompt.setStyleSheet(f"color:{ACCENT_LT}; font-size:32px; font-family:monospace; background:transparent;")
        input_row.addWidget(prompt, 0, Qt.AlignVCenter)

        self.input_box = QTextEdit()
        self.input_box.setPlaceholderText("Ask anything…")
        self.input_box.setMinimumHeight(62)
        self.input_box.setMaximumHeight(120)
        self.input_box.setStyleSheet(f"""
            QTextEdit {{
                background:transparent; color:{TEXT}; font-family:monospace;
                font-size:19px; border:none; padding:4px 0;
            }}
        """)
        self.input_box.installEventFilter(self)
        input_row.addWidget(self.input_box)

        self.send_btn = QPushButton("send ↵")
        self.send_btn.setFixedSize(90, 40)
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.setStyleSheet(f"""
            QPushButton {{ background:{ACCENT}; color:white; font-family:monospace;
                font-size:15px; font-weight:bold; border:none; border-radius:6px; }}
            QPushButton:hover    {{ background:{ACCENT_LT}; color:#1a0a3a; }}
            QPushButton:disabled {{ background:{ACCENT_DIM}; color:#5a4a8a; }}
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

    def _fade_in(self):
        self.anim = QPropertyAnimation(self, b"windowOpacity")
        self.anim.setDuration(180)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.start()

    def _fade_out(self):
        self.anim = QPropertyAnimation(self, b"windowOpacity")
        self.anim.setDuration(140)
        self.anim.setStartValue(self.windowOpacity())
        self.anim.setEndValue(0.0)
        self.anim.setEasingCurve(QEasingCurve.InCubic)
        self.anim.finished.connect(self.close)
        self.anim.start()

    def _add_bubble(self, role, text, ts=""):
        bubble = MessageBubble(role, text, ts)
        self.msg_layout.insertWidget(self.msg_layout.count() - 1, bubble)
        QTimer.singleShot(60, self._scroll_bottom)

    def _add_divider(self, text):
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet(f"color:{TEXT_HINT}; font-size:14px; font-family:monospace; background:transparent; padding:8px 0;")
        self.msg_layout.insertWidget(self.msg_layout.count() - 1, lbl)

    def _scroll_bottom(self):
        self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum())

    def _start_thinking(self):
        self._think_label = QLabel("···")
        self._think_label.setStyleSheet(f"color:{C_THINK}; font-size:22px; font-family:monospace; background:transparent; padding:8px 18px; letter-spacing:4px;")
        self.msg_layout.insertWidget(self.msg_layout.count() - 1, self._think_label)
        self._think_dots = 0
        self._think_timer.start(350)
        QTimer.singleShot(50, self._scroll_bottom)

    def _tick_thinking(self):
        frames = ["·      ", "· ·    ", "· · ·  ", "  · ·  ", "    · ·", "      ·"]
        self._think_dots = (self._think_dots + 1) % len(frames)
        self._think_label.setText(frames[self._think_dots])

    def _stop_thinking(self):
        self._think_timer.stop()
        if self._think_label:
            self._think_label.setParent(None)
            self._think_label = None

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
            QTimer.singleShot(120, self._scroll_bottom)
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
        while self.msg_layout.count() > 1:
            item = self.msg_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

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

        if len(self.history) > 1:
            context = "".join(
                f"{'Human' if m['role']=='user' else 'Assistant'}: {m['text']}\n\n"
                for m in self.history[:-1]
            )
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
