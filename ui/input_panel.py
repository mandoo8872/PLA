"""
Palia-Link AI — Input Panel (Outbound Translation)
Korean text input → English translation output.
"""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)


class InputPanel(QWidget):
    """
    Outbound translation panel.
    User types Korean → presses Enter → emits translate_requested.
    """

    translate_requested = pyqtSignal(str)  # Korean text

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 8)
        layout.setSpacing(4)

        # Section separator
        sep = QFrame()
        sep.setObjectName("separator")
        sep.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep)

        # Title
        title = QLabel("✏️ 한국어 → English")
        title.setObjectName("title_label")
        layout.addWidget(title)

        # Korean input
        self._input = QLineEdit()
        self._input.setPlaceholderText("한국어를 입력하세요... (Enter로 번역)")
        self._input.returnPressed.connect(self._on_submit)
        layout.addWidget(self._input)

        # English output
        self._output = QLabel("")
        self._output.setObjectName("output_text")
        self._output.setWordWrap(True)
        self._output.setMinimumHeight(40)
        self._output.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layout.addWidget(self._output)

    def _on_submit(self):
        text = self._input.text().strip()
        if text:
            self._output.setText("⏳ 번역 중...")
            self.translate_requested.emit(text)

    def set_translation(self, english: str) -> None:
        """Display the translated English text."""
        self._output.setText(english)

    def clear_input(self) -> None:
        self._input.clear()
        self._output.clear()
