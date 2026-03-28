"""
Palia-Link AI — Application Entry Point
Launches the PyQt6 sidebar, capture service, and translation service.
"""

import logging
import sys

from PyQt6.QtWidgets import QApplication

from core.config_manager import ConfigManager
from core.ollama_manager import OllamaManager
from core.pipeline import CaptureService
from core.translation_service import TranslationService
from ui.sidebar import SidebarWindow
from ui.styles import STATUS_OK, STATUS_ERR, STATUS_WAIT


def setup_logging(level: str = "INFO"):
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def main():
    # Config
    cfg = ConfigManager()
    cfg.load()
    setup_logging(cfg.get("log_level", "DEBUG"))
    logger = logging.getLogger("palia_link")
    logger.info("Palia-Link AI starting...")

    # Qt Application
    app = QApplication(sys.argv)
    app.setApplicationName("Palia-Link AI")
    app.setQuitOnLastWindowClosed(True)

    # UI
    sidebar = SidebarWindow(
        width=cfg.get("ui.width", 380),
        opacity=cfg.get("ui.opacity", 0.85),
    )

    # Services
    capture_svc = CaptureService()
    translation_svc = TranslationService()

    # ── Signal Connections ──────────────────────────────────

    # 1. ROI & Config
    sidebar.roi_changed.connect(capture_svc.set_roi)
    sidebar.settings_changed.connect(capture_svc.reload_ocr_engine)
    sidebar.settings_changed.connect(translation_svc.reload_llm_client)

    # 2. Text Extraction Flow
    capture_svc.text_extracted.connect(translation_svc.translate_inbound)

    # 3. Inbound translation to UI
    translation_svc.inbound_ready.connect(sidebar.add_inbound)

    # 4. Outbound Flow (UI -> Translator -> UI)
    sidebar.outbound_requested.connect(translation_svc.translate_outbound)
    translation_svc.outbound_ready.connect(sidebar.set_outbound)

    # 5. Status Indicators
    capture_svc.status_changed.connect(sidebar.set_status)
    translation_svc.status_changed.connect(sidebar.set_status)

    # ── Ollama Manager ────────────────────────────────────────
    ollama_mgr = OllamaManager(
        base_url=cfg.get("ollama_url", "http://localhost:11434"),
        model=cfg.get("model", "gemma2:9b")
    )

    ollama_mgr.status_update.connect(sidebar.set_status)
    ollama_mgr.started.connect(lambda: translation_svc.set_llm_enabled(True))
    ollama_mgr.started.connect(lambda: sidebar.set_ollama_state(True))
    ollama_mgr.started.connect(capture_svc.force_next_capture)
    ollama_mgr.stopped.connect(lambda: translation_svc.set_llm_enabled(False))
    ollama_mgr.stopped.connect(lambda: sidebar.set_ollama_state(False))

    def toggle_ollama():
        if ollama_mgr.is_running:
            ollama_mgr.stop()
        else:
            ollama_mgr.start()
            
    sidebar.ollama_button.clicked.connect(toggle_ollama)

    # Initial state
    translation_svc.set_llm_enabled(False)
    sidebar.set_ollama_state(False)

    # ── Focus Change Detection ─────────────────────────────
    # macOS throttles/stalls rendering and timers for background apps.
    # When the user switches back to our app (or any Qt widget gains focus),
    # force the capture pipeline to reset its diff baseline and trigger
    # a fresh OCR pass. This ensures translations appear immediately
    # instead of waiting for the next visual change.
    def _on_focus_changed(old, new):
        if new is not None:
            logger.debug("FOCUS → app regained focus, forcing capture refresh")
            capture_svc.force_next_capture()

    app.focusChanged.connect(_on_focus_changed)

    # Pause/Resume toggle
    def toggle_pause():
        capture_svc.toggle_pause()
        if capture_svc.is_paused:
            sidebar.toggle_button.setText("▶️ Resume")
            sidebar.set_status(STATUS_WAIT, "Paused")
        else:
            sidebar.toggle_button.setText("⏸️ Pause")
            sidebar.set_status(STATUS_OK, f"Running: {cfg.get('model')}")

    sidebar.toggle_button.clicked.connect(toggle_pause)

    # ── Start ───────────────────────────────────────────────
    
    # Load saved ROI if present
    saved_roi = cfg.get("roi")
    if saved_roi:
        capture_svc.set_roi(
            saved_roi["left"], saved_roi["top"],
            saved_roi["width"], saved_roi["height"],
        )

    # Start Services
    translation_svc.start()
    capture_svc.start()
    
    sidebar.show()

    logger.info("UI shown. Waiting for ROI selection...")
    exit_code = app.exec()

    # Cleanup
    capture_svc.stop()
    translation_svc.stop()
    
    if ollama_mgr.is_running:
        ollama_mgr.stop()
        
    logger.info("Palia-Link AI stopped.")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()

