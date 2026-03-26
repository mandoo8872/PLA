"""
Palia-Link AI — Chat Panel (Inbound Translation Display)
Scrollable log of original + translated chat messages.
"""

from PyQt6.QtCore import Qt, pyqtSlot
from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class ChatBubble(QFrame):
    """Single chat entry: original text (dim) + translated text (bright)."""

    def __init__(self, original: str, translated: str, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(1)

        orig_label = QLabel(original)
        orig_label.setObjectName("original_text")
        orig_label.setWordWrap(True)
        orig_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layout.addWidget(orig_label)

        trans_label = QLabel(translated)
        trans_label.setObjectName("translated_text")
        trans_label.setWordWrap(True)
        trans_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layout.addWidget(trans_label)


class ChatPanel(QWidget):
    """Scrollable chat log for inbound translations."""

    MAX_MESSAGES = 100  # keep memory bounded

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._message_count = 0

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        # Title
        title = QLabel("💬 Inbound Chat")
        title.setObjectName("title_label")
        outer.addWidget(title)

        # Scroll area
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self._container = QWidget()
        self._layout = QVBoxLayout(self._container)
        self._layout.setContentsMargins(4, 4, 4, 4)
        self._layout.setSpacing(6)
        self._layout.addStretch()  # push messages to bottom

        self._scroll.setWidget(self._container)
        outer.addWidget(self._scroll)

    @pyqtSlot(str, str)
    def add_message(self, original: str, translated: str) -> None:
        """Add a new chat bubble and auto-scroll to bottom."""
        bubble = ChatBubble(original, translated)
        # Insert before the stretch
        self._layout.insertWidget(self._layout.count() - 1, bubble)
        self._message_count += 1

        # Trim old messages if needed
        if self._message_count > self.MAX_MESSAGES:
            item = self._layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
            self._message_count -= 1

        # Auto-scroll to bottom
        scrollbar = self._scroll.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def clear(self) -> None:
        """Remove all messages."""
        while self._layout.count() > 1:  # keep the stretch
            item = self._layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
        self._message_count = 0
