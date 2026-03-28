"""
Palia-Link AI — Sidebar Window (Main Widget)
Always-on-top translucent sidebar with chat panel, input panel, and controls.
"""

import logging
from PyQt6.QtCore import QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ui.chat_panel import ChatPanel
from ui.draggable_overlay import DraggableOverlay
from ui.input_panel import InputPanel
from ui.roi_selector import RoiSelector
from ui.roi_passive_box import RoiPassiveBox
from ui.settings_dialog import SettingsDialog
from ui.styles import DARK_QSS, STATUS_OK, STATUS_WAIT
from core.config_manager import ConfigManager

logger = logging.getLogger("palia_link")

class SidebarWindow(DraggableOverlay):
    """
    Main application window — a thin always-on-top sidebar.
    Inherits window dragging & OS transparent overlay functions from DraggableOverlay.
    """

    # Signals for the pipeline to connect
    roi_changed = pyqtSignal(int, int, int, int)
    outbound_requested = pyqtSignal(str)
    settings_changed = pyqtSignal()

    def __init__(
        self,
        width: int = 380,
        opacity: float = 0.85,
        parent=None,
    ):
        super().__init__(parent=parent, opacity=opacity)

        self._cfg = ConfigManager()
        self._width = width
        self._show_passive_roi = False
        self._passive_box = RoiPassiveBox()

        self._setup_window_position()
        self._setup_ui()
        self.setStyleSheet(DARK_QSS)

    # ------------------------------------------------------------------
    # Sizing & Positioning
    # ------------------------------------------------------------------

    def _setup_window_position(self):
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

        self._roi_btn = QPushButton("🎯 ROI")
        self._roi_btn.setToolTip("Select the chat region on screen")
        self._roi_btn.clicked.connect(self._open_roi_selector)
        br_layout.addWidget(self._roi_btn)

        self._roi_vis_btn = QPushButton("👁️")
        self._roi_vis_btn.setToolTip("Toggle Passive ROI Box")
        self._roi_vis_btn.setCheckable(True)
        self._roi_vis_btn.clicked.connect(self._on_roi_vis_toggled)
        br_layout.addWidget(self._roi_vis_btn)

        self._settings_btn = QPushButton("⚙️")
        self._settings_btn.setToolTip("Settings")
        self._settings_btn.clicked.connect(self._open_settings)
        br_layout.addWidget(self._settings_btn)

        self._toggle_btn = QPushButton("⏸️ Pause")
        self._toggle_btn.setToolTip("Pause/resume capture")
        br_layout.addWidget(self._toggle_btn)

        self._ollama_btn = QPushButton("🔴 Ollama OFF")
        self._ollama_btn.setObjectName("ollama_off")
        self._ollama_btn.setToolTip("Start / stop Ollama server")
        br_layout.addWidget(self._ollama_btn)

        self._clear_btn = QPushButton("🗑️")
        self._clear_btn.setToolTip("Clear chat log")
        self._clear_btn.setFixedWidth(36)
        self._clear_btn.clicked.connect(self._on_clear)
        br_layout.addWidget(self._clear_btn)

        root.addWidget(btn_row)

        # --- Chat panel (inbound) ---
        self._chat_panel = ChatPanel()
        
        # 안내 문구 기본값(Welcome messages) 복구
        self._chat_panel.add_message(
            "Welcome to Palia-Link AI!\nPlease set the translation region using the [ROI] button.",
            "Palia-Link AI에 오신 것을 환영합니다!\n상단의 [ROI] 버튼을 눌러 번역할 스크린 영역을 지정해주세요.",
            "ℹ️"
        )
        self._chat_panel.add_message(
            "Make sure your Ollama instance is ON for local translation.",
            "로컬 번역을 위해 우측 상단의 [Ollama] 버튼을 ON으로 켜주세요.",
            "🚀"
        )
        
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
        self._roi_btn.setText("🎯 ROI")
        if self._show_passive_roi:
            self._passive_box.update_roi(left, top, width, height)
        self.show()

    def _on_roi_cancelled(self):
        self.show()

    # ------------------------------------------------------------------
    # Settings & ROI Visibility
    # ------------------------------------------------------------------

    def _on_roi_vis_toggled(self, checked: bool):
        self._show_passive_roi = checked
        if checked:
            roi = self._cfg.get("roi")
            if roi:
                self._passive_box.update_roi(
                    roi.get("left", 0), roi.get("top", 0), 
                    roi.get("width", 0), roi.get("height", 0)
                )
        else:
            self._passive_box.hide_roi()

    def _open_settings(self):
        dialog = SettingsDialog(self)
        dialog.settings_applied.connect(self._on_settings_applied)
        dialog.exec()

    def _on_settings_applied(self):
        new_opacity = self._cfg.get("opacity", 0.85)
        self.set_overlay_opacity(new_opacity)
        logger.info("Sidebar UI updated from settings.")
        self.settings_changed.emit()

    # ------------------------------------------------------------------
    # Public API for Pipeline
    # ------------------------------------------------------------------

    @pyqtSlot(str, str, str)
    def add_inbound(self, original: str, translated: str, lang_flag: str = ""):
        """Add an inbound translation to the chat panel with language flag."""
        self._chat_panel.add_message(original, translated, lang_flag)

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

    @property
    def ollama_button(self):
        return self._ollama_btn

    def set_ollama_state(self, running: bool):
        """Update the Ollama button text and style."""
        if running:
            self._ollama_btn.setText("🟢 Ollama ON")
            self._ollama_btn.setObjectName("ollama_on")
        else:
            self._ollama_btn.setText("🔴 Ollama OFF")
            self._ollama_btn.setObjectName("ollama_off")
        # Force style refresh after objectName change
        self._ollama_btn.style().unpolish(self._ollama_btn)
        self._ollama_btn.style().polish(self._ollama_btn)

    def _on_clear(self):
        self._chat_panel.clear()
        self._input_panel.clear_input()
