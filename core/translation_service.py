"""
Palia-Link AI — Translation Service
Manages background asyncio event loop and delegates translation tasks
to the appropriate LLM client (Ollama/Cloud) without blocking the Qt UI.
"""

import asyncio
import logging
import threading
from collections import deque
from typing import Deque, Optional

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

from core.config_manager import ConfigManager
from inference.glossary import Glossary
from inference.llm_client import create_llm_client
from inference.prompts import build_inbound_prompt, build_outbound_prompt

logger = logging.getLogger("palia_link")

class TranslationService(QObject):
    # Signals → UI
    inbound_ready = pyqtSignal(str, str, str)  # original, translated, lang_flag
    outbound_ready = pyqtSignal(str)           # english text
    status_changed = pyqtSignal(str, str)      # status emoji, tooltip
    error = pyqtSignal(str)
    
    # Internal signal to trigger queue processing
    _process_pending = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cfg = ConfigManager()
        self._glossary = Glossary()

        backend = self._cfg.get("llm_backend", "ollama")
        self._llm = create_llm_client(
            backend=backend,
            base_url=self._cfg.get("ollama_url", "http://localhost:11434"),
            model=self._cfg.get("model", "gemma2:9b"),
        )

        self._context: Deque[str] = deque(maxlen=self._cfg.get("context_window", 5))
        self._busy: bool = False
        self._pending_inbound: Optional[tuple] = None
        self._llm_enabled: bool = True

        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._loop_thread: Optional[threading.Thread] = None
        
        self._process_pending.connect(self._check_pending)

    def start(self):
        """Spin up a dedicated event loop in a daemon thread."""
        self._loop = asyncio.new_event_loop()
        self._loop_thread = threading.Thread(target=self._run_loop, daemon=True)
        self._loop_thread.start()
        logger.info("TranslationService started")
        self._check_health()

    def _run_loop(self):
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    def stop(self):
        if self._loop and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._loop.stop)
        if self._loop_thread:
            self._loop_thread.join(timeout=3)
        if self._loop:
            self._loop.close()
            self._loop = None
        logger.info("TranslationService stopped")

    @pyqtSlot(bool)
    def set_llm_enabled(self, enabled: bool):
        self._llm_enabled = enabled
        logger.info(f"LLM translation {'enabled' if enabled else 'disabled'}")

    @pyqtSlot()
    def reload_llm_client(self):
        """Runtime switch for LLM configurations if settings change."""
        backend = self._cfg.get("llm_backend", "ollama")
        self._llm = create_llm_client(
            backend=backend,
            base_url=self._cfg.get("ollama_url", "http://localhost:11434"),
            model=self._cfg.get("model", "gemma2:9b"),
        )
        # Resize context manually
        new_maxlen = self._cfg.get("context_window", 5)
        if not hasattr(self._context, "maxlen") or self._context.maxlen != new_maxlen:
            self._context = deque(self._context, maxlen=new_maxlen)
            
        logger.info(f"LLM Client reloaded: {backend} / {self._llm.model}")
        self._check_health()

    # ------------------------------------------------------------------
    # Inbound (EN → KR)
    # ------------------------------------------------------------------

    @pyqtSlot(str, str, bool)
    def translate_inbound(self, raw_text: str, lang_flag: str, low_confidence: bool):
        """Asynchronously translates inbound text, queuing if currently busy."""
        if not self._llm_enabled:
            logger.debug("XLATE ✗ LLM disabled, dropping frame")
            return

        if not self._loop or not self._loop.is_running():
            logger.debug("XLATE ✗ event loop not running, dropping frame")
            return

        logger.debug("XLATE → received text (%d chars), busy=%s", len(raw_text), self._busy)
        # Always store the most recent text to guarantee we don't drop the final frame of user scrolling
        self._pending_inbound = (raw_text, lang_flag, low_confidence)
        self._check_pending()

    @pyqtSlot()
    def _check_pending(self):
        """Process the pending inbound translation if the LLM is free."""
        pending = self._pending_inbound
        if self._busy or not pending:
            if self._busy:
                logger.debug("XLATE ⏳ LLM busy, text queued for later")
            return

        # Pop the pending request
        raw_text, lang_flag, low_confidence = pending
        self._pending_inbound = None
        
        self._busy = True
        logger.debug("XLATE → dispatching to LLM (%d chars)", len(raw_text))
        future = asyncio.run_coroutine_threadsafe(
            self._do_translate_inbound(raw_text, low_confidence),
            self._loop,
        )

        threading.Thread(
            target=self._handle_inbound_result,
            args=(raw_text, lang_flag, future),
            daemon=True,
        ).start()

    async def _do_translate_inbound(self, text: str, low_confidence: bool) -> str:
        glossary_hint = self._glossary.build_context_hint(text)
        context_list = list(self._context) if self._context else None

        messages = build_inbound_prompt(
            source_text=text,
            glossary_hint=glossary_hint,
            context_messages=context_list,
            low_confidence=low_confidence,
            custom_prompt=self._cfg.get("system_prompt", ""),
        )
        return await self._llm.chat(messages)

    def _handle_inbound_result(self, raw_text: str, lang_flag: str, future):
        try:
            translated = future.result(timeout=30)
            if translated:
                self._context.append(translated)
                logger.debug("XLATE ✓ translation complete (%d chars)", len(translated))
                self.inbound_ready.emit(raw_text, translated, lang_flag)
            else:
                logger.warning("XLATE ✗ LLM returned empty result")
        except Exception as e:
            logger.error(f"Inbound translation failed: {e}")
            self.inbound_ready.emit(
                raw_text, f"[⚠️ 시스템 메시지: 번역 실패]\n{e}", lang_flag
            )
        finally:
            self._busy = False
            has_pending = self._pending_inbound is not None
            logger.debug("XLATE → busy=False, pending=%s", has_pending)
            self._process_pending.emit()

    # ------------------------------------------------------------------
    # Outbound (KR → EN)
    # ------------------------------------------------------------------

    @pyqtSlot(str)
    def translate_outbound(self, korean_text: str):
        if not self._llm_enabled:
            self.outbound_ready.emit("[🔌 Ollama 가 꺼져있습니다]")
            return

        if self._loop is None or not self._loop.is_running():
            self.outbound_ready.emit("[🔌 Pipeline not running]")
            return

        glossary_hint = self._glossary.build_context_hint(
            self._glossary.inject_kr_to_en(korean_text)
        )
        messages = build_outbound_prompt(
            korean_text,
            glossary_hint,
            custom_prompt=self._cfg.get("system_prompt", ""),
        )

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
    # Health checks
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
                    logger.info(f"LLM Service connected: {self._llm.model}")
                    self.status_changed.emit("🟢", f"Connected: {self._llm.model}")
                else:
                    logger.warning("LLM Service not reachable")
                    self.status_changed.emit("🔴", "LLM Unreachable")
            except Exception:
                logger.warning("LLM Health check failed")
                self.status_changed.emit("🔴", "LLM Unreachable")

        threading.Thread(target=_on_health, daemon=True).start()
