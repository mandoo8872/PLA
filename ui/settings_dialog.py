"""
Palia-Link AI - Settings Dialog
Provides a GUI configuration manager for General & Game-specific profiles.
"""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QWidget,
    QLabel,
    QSlider,
    QSpinBox,
    QLineEdit,
    QPushButton,
    QComboBox,
    QFormLayout,
    QGroupBox,
)

from core.config_manager import ConfigManager
from ui.styles import DARK_QSS


class SettingsDialog(QDialog):
    """
    Settings UI dialog fetching/saving to ConfigManager.
    Emits settings_applied when the user hits 'Save'.
    """

    settings_applied = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🔗 Palia-Link AI Settings")
        self.resize(500, 450)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setStyleSheet(DARK_QSS)

        self._cfg = ConfigManager()
        self._setup_ui()
        self._load_current_values()

    def _setup_ui(self):
        root = QVBoxLayout(self)

        tabs = QTabWidget()
        root.addWidget(tabs)

        # Tab 1: General Settings
        gen_tab = QWidget()
        gen_layout = QFormLayout(gen_tab)
        
        self.cmb_ocr_engine = QComboBox()
        self.cmb_ocr_engine.addItems(["Tesseract", "PaddleOCR"])
        gen_layout.addRow("OCR Engine:", self.cmb_ocr_engine)

        self.sld_opacity = QSlider(Qt.Orientation.Horizontal)
        self.sld_opacity.setRange(10, 100)  # 10% to 100%
        self.sld_opacity.setTickInterval(5)
        gen_layout.addRow("App Opacity (%):", self.sld_opacity)

        self.txt_ollama_model = QLineEdit()
        gen_layout.addRow("Ollama Model:", self.txt_ollama_model)

        self.txt_ollama_host = QLineEdit()
        gen_layout.addRow("Ollama Endpoint:", self.txt_ollama_host)
        
        tabs.addTab(gen_tab, "General")

        # Tab 2: Profile (Palia) Settings
        prof_tab = QWidget()
        prof_layout = QVBoxLayout(prof_tab)

        # Basic game sets
        g_basic = QGroupBox("Capture Preferences")
        gb_layout = QFormLayout(g_basic)
        self.spn_fps = QSpinBox()
        self.spn_fps.setRange(1, 10)
        self.spn_fps.setSuffix(" fps")
        gb_layout.addRow("Capture Rate:", self.spn_fps)
        prof_layout.addWidget(g_basic)

        # Anchor Pixel Settings
        g_anchor = QGroupBox("Anchor Pixel Gate (Stability)")
        ga_layout = QFormLayout(g_anchor)

        ax_layout = QHBoxLayout()
        self.spn_anchor_x = QSpinBox()
        self.spn_anchor_x.setRange(0, 9999)
        self.spn_anchor_y = QSpinBox()
        self.spn_anchor_y.setRange(0, 9999)
        ax_layout.addWidget(QLabel("X:"))
        ax_layout.addWidget(self.spn_anchor_x)
        ax_layout.addWidget(QLabel("Y:"))
        ax_layout.addWidget(self.spn_anchor_y)
        ga_layout.addRow(QLabel("Coordinates:"), ax_layout)

        rgb_layout = QHBoxLayout()
        self.spn_anchor_r = QSpinBox()
        self.spn_anchor_r.setRange(0, 255)
        self.spn_anchor_g = QSpinBox()
        self.spn_anchor_g.setRange(0, 255)
        self.spn_anchor_b = QSpinBox()
        self.spn_anchor_b.setRange(0, 255)
        rgb_layout.addWidget(QLabel("R:"))
        rgb_layout.addWidget(self.spn_anchor_r)
        rgb_layout.addWidget(QLabel("G:"))
        rgb_layout.addWidget(self.spn_anchor_g)
        rgb_layout.addWidget(QLabel("B:"))
        rgb_layout.addWidget(self.spn_anchor_b)
        ga_layout.addRow(QLabel("Target RGB:"), rgb_layout)

        self.spn_anchor_tol = QSpinBox()
        self.spn_anchor_tol.setRange(0, 255)
        ga_layout.addRow("Tolerance:", self.spn_anchor_tol)

        prof_layout.addWidget(g_anchor)
        prof_layout.addStretch()

        tabs.addTab(prof_tab, "Game Profile")

        # Dialog Buttons
        btn_box = QHBoxLayout()
        btn_box.addStretch()
        
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(btn_cancel)

        btn_save = QPushButton("Save & Apply")
        btn_save.clicked.connect(self._save_and_apply)
        btn_box.addWidget(btn_save)

        root.addLayout(btn_box)

    def _load_current_values(self):
        """Populate UI form with values from ConfigManager."""
        # General
        engine = self._cfg.get("ocr_engine", "tesseract").lower()
        idx = self.cmb_ocr_engine.findText("PaddleOCR", Qt.MatchFlag.MatchFixedString) if engine == "paddleocr" else 0
        if idx >= 0:
            self.cmb_ocr_engine.setCurrentIndex(idx)

        opacity_val = int(self._cfg.get("opacity", 0.85) * 100)
        self.sld_opacity.setValue(opacity_val)
        
        self.txt_ollama_model.setText(self._cfg.get("ollama_model", "kr-sys/mistral-ko-q5:latest"))
        self.txt_ollama_host.setText(self._cfg.get("ollama_host", "http://localhost:11434"))

        # Profile
        self.spn_fps.setValue(self._cfg.get("capture_fps", 3))

        anchor = self._cfg.get("anchor_pixel") or {}
        self.spn_anchor_x.setValue(anchor.get("x", 0))
        self.spn_anchor_y.setValue(anchor.get("y", 0))
        self.spn_anchor_r.setValue(anchor.get("r", 0))
        self.spn_anchor_g.setValue(anchor.get("g", 0))
        self.spn_anchor_b.setValue(anchor.get("b", 0))
        self.spn_anchor_tol.setValue(anchor.get("tolerance", 20))

    def _save_and_apply(self):
        """Write form values back to ConfigManager."""
        self._cfg.set("ocr_engine", self.cmb_ocr_engine.currentText().lower())
        self._cfg.set("opacity", self.sld_opacity.value() / 100.0)
        self._cfg.set("ollama_model", self.txt_ollama_model.text().strip())
        self._cfg.set("ollama_host", self.txt_ollama_host.text().strip())
        self._cfg.set("capture_fps", self.spn_fps.value())

        # Build anchor dict
        anchor_dict = {
            "x": self.spn_anchor_x.value(),
            "y": self.spn_anchor_y.value(),
            "r": self.spn_anchor_r.value(),
            "g": self.spn_anchor_g.value(),
            "b": self.spn_anchor_b.value(),
            "tolerance": self.spn_anchor_tol.value(),
        }
        self._cfg.set("anchor_pixel", anchor_dict)

        self._cfg.save()  # Ensure deep_merge into file
        self.settings_applied.emit()
        self.accept()
