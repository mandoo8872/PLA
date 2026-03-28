"""
Palia-Link AI — Capture Service
Runs the QTimer loop for screen capturing and synchronous OCR processing,
and delegates text to TranslationService.
"""

import logging
from PyQt6.QtCore import QObject, QTimer, pyqtSignal, pyqtSlot

from capture.vision_node import VisionNode
from core.config_manager import ConfigManager
from inference.language_detector import detect_language
from ocr.ocr_node import OcrNode, OcrOutput

logger = logging.getLogger("palia_link")

class CaptureService(QObject):
    """
    Background worker that runs Vision → OCR in a QTimer loop.
    Emits raw text and metadata so TranslationService can handle LLM calls.
    """

    # Signals
    text_extracted = pyqtSignal(str, str, bool)  # raw_text, lang_flag, low_confidence
    status_changed = pyqtSignal(str, str)        # emoji, tooltip

    def __init__(self, parent=None):
        super().__init__(parent)

        self._cfg = ConfigManager()
        self._vision = VisionNode(
            roi=self._cfg.get("roi"),
            change_threshold=self._cfg.get("change_threshold", 0.01),
            min_text_density=self._cfg.get("min_text_density", 0.005),
            capture_fps=self._cfg.get("capture_fps", 3),
            anchor_pixel=self._cfg.get("anchor_pixel"),
        )
        self._ocr = OcrNode(
            confidence_min=self._cfg.get("ocr_confidence_min", 0.6),
            engine=self._cfg.get("ocr_engine", "tesseract"),
        )

        self._last_ocr_text: str = ""
        self._paused: bool = False

        # Timer for capture loop
        interval_ms = int(self._vision.capture_interval * 1000)
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._tick)

    def start(self):
        self._timer.start()
        logger.info("CaptureService started")

    def stop(self):
        self._timer.stop()
        logger.info("CaptureService stopped")

    def toggle_pause(self):
        self._paused = not self._paused
        state = "paused" if self._paused else "running"
        logger.info(f"CaptureService {state}")

    @property
    def is_paused(self) -> bool:
        return self._paused

    # ------------------------------------------------------------------
    # Settings & Configuration 
    # ------------------------------------------------------------------

    @pyqtSlot(int, int, int, int)
    def set_roi(self, left: int, top: int, width: int, height: int):
        self._vision.set_roi(left, top, width, height)
        self._cfg.set("roi", {
            "left": left, "top": top,
            "width": width, "height": height,
        })
        self._last_ocr_text = ""
        self.status_changed.emit("🎯", f"ROI: {width}×{height}")

    @pyqtSlot()
    def force_next_capture(self):
        """Force capturing on the next tick by resetting diff baseline."""
        self._vision._prev_gray = None
        self._last_ocr_text = ""

    @pyqtSlot()
    def reload_ocr_engine(self):
        """Runtime switch for the OCR node if settings change."""
        engine = self._cfg.get("ocr_engine", "tesseract")
        conf = self._cfg.get("ocr_confidence_min", 0.6)
        logger.info(f"Reloading OCR Engine: {engine}")
        self._ocr = OcrNode(confidence_min=conf, engine=engine)

    # ------------------------------------------------------------------
    # Capture → OCR loop
    # ------------------------------------------------------------------

    def _tick(self):
        """One iteration of the capture loop (runs on Qt main thread)."""
        if self._paused or self._vision.roi is None:
            return

        frame = self._vision.capture_if_changed()
        if frame is None:
            # Normal: screen hasn't changed since last capture
            return

        logger.debug("PIPE ✓ frame captured (%dx%d)", frame.shape[1], frame.shape[0])

        # OCR (fast enough, runs on main thread)
        ocr_output: OcrOutput = self._ocr.extract(frame)
        if not ocr_output.combined_text:
            logger.debug("PIPE ✗ OCR returned empty text")
            return

        if ocr_output.combined_text == self._last_ocr_text:
            logger.debug("PIPE ✗ OCR text unchanged (dedup)")
            return

        self._last_ocr_text = ocr_output.combined_text
        raw_text = ocr_output.combined_text

        logger.debug("PIPE ✓ new text (%d chars): %.60s…", len(raw_text), raw_text)

        # Language Detection
        _lang_code, lang_flag = detect_language(raw_text)

        low_conf = ocr_output.avg_confidence < 0.7

        # Pass data to TranslationService via signal
        logger.debug("PIPE → emitting text_extracted signal")
        self.text_extracted.emit(raw_text, lang_flag, low_conf)
