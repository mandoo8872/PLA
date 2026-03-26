"""
Palia-Link AI — Application Entry Point
Launches the PyQt6 sidebar and pipeline.
"""

import logging
import sys

from PyQt6.QtWidgets import QApplication

from core.config_manager import ConfigManager
from core.pipeline import PipelineWorker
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
    setup_logging(cfg.get("log_level", "INFO"))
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

    # Pipeline
    pipeline = PipelineWorker()

    # ── Signal Connections ──────────────────────────────────
    # ROI: UI → Pipeline
    sidebar.roi_changed.connect(pipeline.set_roi)

    # Inbound: Pipeline → UI
    pipeline.inbound_ready.connect(sidebar.add_inbound)

    # Outbound: UI → Pipeline → UI
    sidebar.outbound_requested.connect(pipeline.translate_outbound)
    pipeline.outbound_ready.connect(sidebar.set_outbound)

    # Status: Pipeline → UI
    pipeline.status_changed.connect(sidebar.set_status)

    # Pause/Resume toggle
    def toggle_pause():
        pipeline.toggle_pause()
        if pipeline.is_paused:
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
        pipeline.set_roi(
            saved_roi["left"], saved_roi["top"],
            saved_roi["width"], saved_roi["height"],
        )

    pipeline.start()
    sidebar.show()

    logger.info("UI shown. Waiting for ROI selection...")
    exit_code = app.exec()

    # Cleanup
    pipeline.stop()
    logger.info("Palia-Link AI stopped.")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
