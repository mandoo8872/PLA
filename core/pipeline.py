"""
Palia-Link AI — Pipeline Orchestrator
Connects Vision → OCR → LLM nodes in a timed loop + handles outbound.
LLM calls run in a background thread to avoid blocking the Qt UI.
"""

import asyncio
import logging
import threading
from collections import deque
from typing import Deque, Optional

from PyQt6.QtCore import QObject, QTimer, pyqtSignal, pyqtSlot

from capture.vision_node import VisionNode
from core.config_manager import ConfigManager
from inference.glossary import Glossary
from inference.llm_client import LlmClient
from inference.prompts import build_inbound_prompt, build_outbound_prompt
from ocr.ocr_node import OcrNode, OcrOutput

logger = logging.getLogger("palia_link")


class PipelineWorker(QObject):
    """
    Background worker that runs Vision → OCR → LLM in a QTimer loop.
    LLM calls are dispatched to a background thread so the UI never freezes.
    """

    # Signals → UI
    inbound_ready = pyqtSignal(str, str)   # original, translated
    outbound_ready = pyqtSignal(str)       # english text
    status_changed = pyqtSignal(str, str)  # status emoji, tooltip
    error = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self._cfg = ConfigManager()
        self._vision = VisionNode(
            roi=self._cfg.get("roi"),
            diff_threshold=self._cfg.get("diff_threshold", 0.95),
            capture_fps=self._cfg.get("capture_fps", 3),
        )
        self._ocr = OcrNode(
            confidence_min=self._cfg.get("ocr_confidence_min", 0.6),
        )
        self._glossary = Glossary()
        self._llm = LlmClient(
            base_url=self._cfg.get("ollama_url", "http://localhost:11434"),
            model=self._cfg.get("model", "gemma2:9b"),
        )

        # Context window: last N translated messages
        self._context: Deque[str] = deque(
            maxlen=self._cfg.get("context_window", 5)
        )
        self._last_ocr_text: str = ""
        self._paused: bool = False
        self._busy: bool = False  # guard against overlapping LLM calls

        # Background event loop for async LLM calls
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._loop_thread: Optional[threading.Thread] = None

        # Timer for capture loop
        interval_ms = int(self._vision.capture_interval * 1000)
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._tick)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self):
        """Start the capture loop and background async loop."""
        # Spin up a dedicated event loop in a daemon thread
        self._loop = asyncio.new_event_loop()
        self._loop_thread = threading.Thread(
            target=self._run_loop, daemon=True
        )
        self._loop_thread.start()
        self._timer.start()
        logger.info("Pipeline started")
        self._check_health()

    def _run_loop(self):
        """Run the asyncio event loop in a background thread."""
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    def stop(self):
        self._timer.stop()
        if self._loop and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._loop.stop)
        if self._loop_thread:
            self._loop_thread.join(timeout=3)
        if self._loop:
            self._loop.close()
            self._loop = None
        logger.info("Pipeline stopped")

    def toggle_pause(self):
        self._paused = not self._paused
        state = "paused" if self._paused else "running"
        logger.info(f"Pipeline {state}")

    @property
    def is_paused(self) -> bool:
        return self._paused

    # ------------------------------------------------------------------
    # ROI
    # ------------------------------------------------------------------

    @pyqtSlot(int, int, int, int)
    def set_roi(self, left: int, top: int, width: int, height: int):
        self._vision.set_roi(left, top, width, height)
        self._cfg.set("roi", {
            "left": left, "top": top,
            "width": width, "height": height,
        })
        self.status_changed.emit("🟢", f"ROI: {width}×{height}")

    # ------------------------------------------------------------------
    # Capture → OCR → LLM loop
    # ------------------------------------------------------------------

    def _tick(self):
        """One iteration of the capture loop (runs on Qt main thread)."""
        if self._paused or self._busy:
            return
        if self._vision.roi is None:
            return

        frame = self._vision.capture_if_changed()
        if frame is None:
            return  # no change → skip

        # OCR (fast, runs on main thread)
        ocr_output: OcrOutput = self._ocr.extract(frame)
        if not ocr_output.combined_text:
            return

        # De-duplicate: skip if text is identical to last
        if ocr_output.combined_text == self._last_ocr_text:
            return
        self._last_ocr_text = ocr_output.combined_text

        # Dispatch LLM translation to the background thread
        raw_text = ocr_output.combined_text
        low_conf = ocr_output.avg_confidence < 0.7
        self._busy = True

        if self._loop and self._loop.is_running():
            future = asyncio.run_coroutine_threadsafe(
                self._translate_inbound(raw_text, low_conf),
                self._loop,
            )
            # Use a thread to wait for the result and emit signal
            threading.Thread(
                target=self._handle_inbound_result,
                args=(raw_text, future),
                daemon=True,
            ).start()

    def _handle_inbound_result(self, raw_text: str, future):
        """Wait for async result in a thread, then emit Qt signal."""
        try:
            translated = future.result(timeout=30)
            if translated:
                self._context.append(translated)
                self.inbound_ready.emit(raw_text, translated)
        except Exception as e:
            logger.error(f"Inbound translation failed: {e}")
            self.error.emit(str(e))
        finally:
            self._busy = False

    async def _translate_inbound(self, text: str, low_confidence: bool) -> str:
        """EN → KR translation via Ollama."""
        glossary_hint = self._glossary.build_context_hint(text)
        context_list = list(self._context) if self._context else None

        messages = build_inbound_prompt(
            source_text=text,
            glossary_hint=glossary_hint,
            context_messages=context_list,
            low_confidence=low_confidence,
        )
        return await self._llm.chat(messages)

    # ------------------------------------------------------------------
    # Outbound (KR → EN)
    # ------------------------------------------------------------------

    @pyqtSlot(str)
    def translate_outbound(self, korean_text: str):
        """Translate Korean text to English for sending in game chat."""
        if self._loop is None or not self._loop.is_running():
            self.outbound_ready.emit("[🔌 Pipeline not running]")
            return

        glossary_hint = self._glossary.build_context_hint(
            self._glossary.inject_kr_to_en(korean_text)
        )
        messages = build_outbound_prompt(korean_text, glossary_hint)

        future = asyncio.run_coroutine_threadsafe(
            self._llm.chat(messages), self._loop
        )

        def _on_done():
            try:
                result = future.result(timeout=30)
                self.outbound_ready.emit(result)
            except Exception as e:
                logger.error(f"Outbound translation failed: {e}")
                self.outbound_ready.emit(f"[⚠️ 오류: {e}]")

        threading.Thread(target=_on_done, daemon=True).start()

    # ------------------------------------------------------------------
    # Health
    # ------------------------------------------------------------------

    def _check_health(self):
        if self._loop is None or not self._loop.is_running():
            return

        future = asyncio.run_coroutine_threadsafe(
            self._llm.check_health(), self._loop
        )

        def _on_health():
            try:
                healthy = future.result(timeout=5)
                if healthy:
                    logger.info(f"Ollama connected: {self._llm.model}")
                    self.status_changed.emit("🟢", f"Connected: {self._llm.model}")
                else:
                    logger.warning("Ollama not reachable")
                    self.status_changed.emit("🔴", "Ollama not reachable")
            except Exception:
                logger.warning("Ollama health check failed")
                self.status_changed.emit("🔴", "Ollama not reachable")

        threading.Thread(target=_on_health, daemon=True).start()
