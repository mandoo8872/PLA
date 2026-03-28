"""
Palia-Link AI — Dark Theme Styles
QSS stylesheet and constants for the sidebar UI.
"""

DARK_QSS = """
/* ── Global ─────────────────────────────────────────────── */
QWidget {
    background-color: rgba(18, 18, 24, 220);
    color: #e0e0e0;
    font-family: "Noto Sans CJK KR", "Malgun Gothic", "Apple SD Gothic Neo", sans-serif;
    font-size: 13px;
}

/* ── Scroll Area ────────────────────────────────────────── */
QScrollArea {
    border: none;
    background: transparent;
}
QScrollArea > QWidget > QWidget {
    background: transparent;
}
QScrollBar:vertical {
    background: rgba(40, 40, 50, 180);
    width: 6px;
    border-radius: 3px;
}
QScrollBar::handle:vertical {
    background: rgba(120, 120, 140, 150);
    border-radius: 3px;
    min-height: 30px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

/* ── Chat Bubbles ───────────────────────────────────────── */
QLabel#original_text {
    color: #aaaaaa;
    font-size: 11px;
    padding: 2px 8px;
}
QLabel#translated_text {
    color: #ffffff;
    font-size: 13px;
    padding: 4px 10px;
    background: rgba(55, 65, 90, 180);
    border-radius: 8px;
    margin: 2px 4px;
}

/* ── Input Panel ────────────────────────────────────────── */
QLineEdit {
    background: rgba(35, 35, 50, 200);
    border: 1px solid rgba(80, 80, 120, 150);
    border-radius: 6px;
    padding: 8px 12px;
    color: #ffffff;
    font-size: 13px;
    selection-background-color: rgba(100, 120, 200, 150);
}
QLineEdit:focus {
    border: 1px solid rgba(120, 140, 255, 200);
}

QLabel#output_text {
    color: #8cc8ff;
    font-size: 13px;
    padding: 6px 10px;
    background: rgba(30, 50, 80, 180);
    border-radius: 6px;
    margin: 4px;
}

/* ── Buttons ────────────────────────────────────────────── */
QPushButton {
    background: rgba(50, 60, 90, 200);
    border: 1px solid rgba(80, 90, 130, 150);
    border-radius: 5px;
    padding: 5px 12px;
    color: #d0d0e0;
    font-size: 11px;
}
QPushButton:hover {
    background: rgba(70, 80, 120, 220);
    border-color: rgba(120, 140, 200, 200);
}
QPushButton:pressed {
    background: rgba(40, 50, 80, 250);
}

/* ── Status Indicator ───────────────────────────────────── */
QLabel#status_dot {
    font-size: 10px;
    padding: 0 4px;
}

/* ── Separator ──────────────────────────────────────────── */
QFrame#separator {
    background: rgba(80, 80, 120, 100);
    max-height: 1px;
    margin: 4px 8px;
}

/* ── Title Bar ──────────────────────────────────────────── */
QLabel#title_label {
    color: #9090b0;
    font-size: 11px;
    font-weight: bold;
    padding: 4px 8px;
}

/* ── Ollama Toggle Button ──────────────────────────────── */
QPushButton#ollama_on {
    background: rgba(30, 80, 50, 220);
    border: 1px solid rgba(60, 160, 90, 200);
    color: #a0f0b0;
}
QPushButton#ollama_on:hover {
    background: rgba(40, 100, 60, 240);
    border-color: rgba(80, 200, 110, 220);
}
QPushButton#ollama_off {
    background: rgba(80, 35, 35, 220);
    border: 1px solid rgba(160, 60, 60, 200);
    color: #f0a0a0;
}
QPushButton#ollama_off:hover {
    background: rgba(100, 45, 45, 240);
    border-color: rgba(200, 80, 80, 220);
}
"""

# Status indicator colors
STATUS_OK = "🟢"
STATUS_ERR = "🔴"
STATUS_WAIT = "🟡"
