"""
Palia-Link AI — Sidebar Window (Main Widget)
Always-on-top translucent sidebar with chat panel, input panel, and controls.
"""

import asyncio
import logging
from typing import Optional

from PyQt6.QtCore import Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from ui.chat_panel import ChatPanel
from ui.input_panel import InputPanel
from ui.roi_selector import RoiSelector
from ui.styles import DARK_QSS, STATUS_OK, STATUS_ERR, STATUS_WAIT

logger = logging.getLogger("palia_link")


class SidebarWindow(QWidget):
    """
    Main application window — a thin always-on-top sidebar.
    """

    # Signals for the pipeline to connect
    roi_changed = pyqtSignal(int, int, int, int)
    outbound_requested = pyqtSignal(str)

    def __init__(
        self,
        width: int = 380,
        opacity: float = 0.85,
        parent=None,
    ):
        super().__init__(parent)

        self._width = width
        self._opacity = opacity
        self._dragging = False
        self._drag_start = None

        self._setup_window()
        self._setup_ui()
        self.setStyleSheet(DARK_QSS)

    # ------------------------------------------------------------------
    # Window Setup
    # ------------------------------------------------------------------

    def _setup_window(self):
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowOpacity(self._opacity)
        self.setFixedWidth(self._width)
        self.setMinimumHeight(400)
        self.resize(self._width, 700)

        # Position on the right edge of the screen
        from PyQt6.QtWidgets import QApplication
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            self.move(geo.right() - self._width - 10, geo.top() + 50)

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- Title bar (draggable) ---
        title_bar = QWidget()
        title_bar.setFixedHeight(32)
        tb_layout = QHBoxLayout(title_bar)
        tb_layout.setContentsMargins(10, 4, 10, 4)

        self._title = QLabel("🔗 Palia-Link AI")
        self._title.setObjectName("title_label")
        tb_layout.addWidget(self._title)

        tb_layout.addStretch()

        self._status_dot = QLabel(STATUS_WAIT)
        self._status_dot.setObjectName("status_dot")
        self._status_dot.setToolTip("Initializing...")
        tb_layout.addWidget(self._status_dot)

        root.addWidget(title_bar)

        # --- Control buttons ---
        btn_row = QWidget()
        br_layout = QHBoxLayout(btn_row)
        br_layout.setContentsMargins(8, 0, 8, 4)
        br_layout.setSpacing(4)

        self._roi_btn = QPushButton("🎯 Select ROI")
        self._roi_btn.setToolTip("Select the chat region on screen")
        self._roi_btn.clicked.connect(self._open_roi_selector)
        br_layout.addWidget(self._roi_btn)

        self._toggle_btn = QPushButton("⏸️ Pause")
        self._toggle_btn.setToolTip("Pause/resume capture")
        br_layout.addWidget(self._toggle_btn)

        self._clear_btn = QPushButton("🗑️")
        self._clear_btn.setToolTip("Clear chat log")
        self._clear_btn.setFixedWidth(36)
        self._clear_btn.clicked.connect(self._on_clear)
        br_layout.addWidget(self._clear_btn)

        root.addWidget(btn_row)

        # --- Chat panel (inbound) ---
        self._chat_panel = ChatPanel()
        root.addWidget(self._chat_panel, stretch=1)

        # --- Input panel (outbound) ---
        self._input_panel = InputPanel()
        self._input_panel.translate_requested.connect(
            lambda text: self.outbound_requested.emit(text)
        )
        root.addWidget(self._input_panel)

    # ------------------------------------------------------------------
    # ROI Selection
    # ------------------------------------------------------------------

    def _open_roi_selector(self):
        """Launch the full-screen ROI selection overlay."""
        self.hide()
        QTimer.singleShot(200, self._show_roi_selector)

    def _show_roi_selector(self):
        self._roi_overlay = RoiSelector()
        self._roi_overlay.roi_selected.connect(self._on_roi_selected)
        self._roi_overlay.cancelled.connect(self._on_roi_cancelled)
        self._roi_overlay.show()

    @pyqtSlot(int, int, int, int)
    def _on_roi_selected(self, left, top, width, height):
        logger.info(f"ROI set: ({left}, {top}) {width}×{height}")
        self.roi_changed.emit(left, top, width, height)
        self._roi_btn.setText(f"🎯 {width}×{height}")
        self.show()

    def _on_roi_cancelled(self):
        self.show()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @pyqtSlot(str, str)
    def add_inbound(self, original: str, translated: str):
        """Add an inbound (EN→KR) translation to the chat panel."""
        self._chat_panel.add_message(original, translated)

    @pyqtSlot(str)
    def set_outbound(self, english: str):
        """Display an outbound (KR→EN) translation result."""
        self._input_panel.set_translation(english)

    def set_status(self, status: str, tooltip: str = ""):
        """Update the status indicator."""
        self._status_dot.setText(status)
        if tooltip:
            self._status_dot.setToolTip(tooltip)

    @property
    def toggle_button(self):
        return self._toggle_btn

    def _on_clear(self):
        self._chat_panel.clear()
        self._input_panel.clear_input()

    # ------------------------------------------------------------------
    # Dragging (title bar)
    # ------------------------------------------------------------------

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            # Only drag from the top 32px
            if event.pos().y() <= 32:
                self._dragging = True
                self._drag_start = event.globalPosition().toPoint() - self.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging and self._drag_start:
            self.move(event.globalPosition().toPoint() - self._drag_start)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._dragging = False
        super().mouseReleaseEvent(event)
