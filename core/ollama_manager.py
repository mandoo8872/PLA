"""
Palia-Link AI — Ollama Process Manager
Starts/stops the ollama serve process and loads/unloads models.
"""

import logging
import shutil
import subprocess
import threading
import time
from typing import Optional

from PyQt6.QtCore import QObject, pyqtSignal

try:
    import aiohttp
except ImportError:
    aiohttp = None  # type: ignore

logger = logging.getLogger("palia_link")


class OllamaManager(QObject):
    """
    Manages the lifecycle of an `ollama serve` process.

    Signals
    -------
    started   – emitted when the server is up and the model is loaded.
    stopped   – emitted after the server process has been terminated.
    status_update(str, str) – (emoji, message) for the UI status bar.
    error(str) – emitted on failure.
    """

    started = pyqtSignal()
    stopped = pyqtSignal()
    status_update = pyqtSignal(str, str)   # emoji, message
    error = pyqtSignal(str)

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "gemma2:9b",
        parent=None,
    ):
        super().__init__(parent)
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._process: Optional[subprocess.Popen] = None
        self._running = False
        self._busy = False  # prevent double-click

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self):
        """Start ollama serve + load model in a background thread."""
        if self._busy or self._running:
            return
        self._busy = True
        self.status_update.emit("🟡", "Ollama 시작 중…")
        threading.Thread(target=self._do_start, daemon=True).start()

    def stop(self):
        """Unload model + stop ollama serve in a background thread."""
        if self._busy or not self._running:
            return
        self._busy = True
        self.status_update.emit("🟡", "Ollama 종료 중…")
        threading.Thread(target=self._do_stop, daemon=True).start()

    # ------------------------------------------------------------------
    # Internal — runs in background threads
    # ------------------------------------------------------------------

    def _do_start(self):
        try:
            # 1. Check if ollama binary exists
            ollama_bin = shutil.which("ollama")
            if not ollama_bin:
                self.error.emit("ollama 바이너리를 찾을 수 없습니다")
                self.status_update.emit("🔴", "ollama not found")
                self._busy = False
                return

            # 2. Check if already serving (maybe user started it externally)
            if self._health_check():
                logger.info("Ollama already running externally")
            else:
                # Start ollama serve
                self._process = subprocess.Popen(
                    [ollama_bin, "serve"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                logger.info("Started ollama serve (PID %s)", self._process.pid)

                # Wait for health (up to 15 s)
                if not self._wait_for_health(timeout=15):
                    self.error.emit("Ollama 서버 시작 시간 초과")
                    self.status_update.emit("🔴", "Ollama start timeout")
                    self._kill_process()
                    self._busy = False
                    return

            # 3. Load model (warm start)
            self._load_model()

            self._running = True
            self._busy = False
            self.status_update.emit("🟢", f"Ollama ON — {self.model}")
            self.started.emit()
            logger.info("Ollama ready: %s", self.model)

        except Exception as e:
            logger.error("Ollama start failed: %s", e)
            self.error.emit(str(e))
            self.status_update.emit("🔴", "Ollama start failed")
            self._busy = False

    def _do_stop(self):
        try:
            # 1. Unload model
            self._unload_model()

            # 2. Terminate process (only if we started it)
            self._kill_process()

            self._running = False
            self._busy = False
            self.status_update.emit("🔴", "Ollama OFF")
            self.stopped.emit()
            logger.info("Ollama stopped")

        except Exception as e:
            logger.error("Ollama stop failed: %s", e)
            self.error.emit(str(e))
            self._running = False
            self._busy = False

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _health_check(self) -> bool:
        """Synchronous health check via GET /api/tags."""
        import urllib.request
        try:
            req = urllib.request.Request(f"{self.base_url}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=3) as resp:
                return resp.status == 200
        except Exception:
            return False

    def _wait_for_health(self, timeout: float = 15) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._health_check():
                return True
            # Also check if the process died
            if self._process and self._process.poll() is not None:
                return False
            time.sleep(0.5)
        return False

    def _load_model(self):
        """Send a dummy generate request with keep_alive to preload the model."""
        import urllib.request
        import json

        payload = json.dumps({
            "model": self.model,
            "prompt": "",
            "keep_alive": "10m",
        }).encode()
        try:
            req = urllib.request.Request(
                f"{self.base_url}/api/generate",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                # Drain the response
                resp.read()
            logger.info("Model loaded: %s", self.model)
        except Exception as e:
            logger.warning("Model load request: %s", e)

    def _unload_model(self):
        """Unload the model by setting keep_alive to 0."""
        import urllib.request
        import json

        payload = json.dumps({
            "model": self.model,
            "prompt": "",
            "keep_alive": 0,
        }).encode()
        try:
            req = urllib.request.Request(
                f"{self.base_url}/api/generate",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()
            logger.info("Model unloaded: %s", self.model)
        except Exception as e:
            logger.warning("Model unload request: %s", e)

    def _kill_process(self):
        """Terminate the ollama process we spawned."""
        if self._process is None:
            return
        try:
            self._process.terminate()
            self._process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait(timeout=3)
        except Exception as e:
            logger.warning("Kill process error: %s", e)
        finally:
            self._process = None
