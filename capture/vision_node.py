"""
Palia-Link AI — Vision Node (The Scout)
Screen capture with visual-diff gating to minimize OCR calls.
"""

import time
from typing import Optional, Tuple

import numpy as np

try:
    import mss
    import mss.tools
except ImportError:
    mss = None  # type: ignore

try:
    from skimage.metrics import structural_similarity as ssim
except ImportError:
    ssim = None  # type: ignore


class VisionNode:
    """Captures a screen region and fires only when the frame changes."""

    def __init__(
        self,
        roi: Optional[dict] = None,
        diff_threshold: float = 0.95,
        capture_fps: int = 3,
    ):
        """
        Args:
            roi: {"left": x, "top": y, "width": w, "height": h} or None.
            diff_threshold: SSIM threshold – skip OCR if above this.
            capture_fps: Target captures per second.
        """
        self.roi = roi
        self.diff_threshold = diff_threshold
        self.capture_interval = 1.0 / max(capture_fps, 1)
        self._prev_gray: Optional[np.ndarray] = None
        self._sct: Optional[object] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_roi(self, left: int, top: int, width: int, height: int) -> None:
        """Update the region of interest."""
        self.roi = {"left": left, "top": top, "width": width, "height": height}
        self._prev_gray = None  # reset diff baseline

    def capture(self) -> Optional[np.ndarray]:
        """
        Capture the ROI from screen.
        Returns an RGB numpy array or None if mss is unavailable / ROI unset.
        """
        if mss is None or self.roi is None:
            return None

        if self._sct is None:
            self._sct = mss.mss()

        monitor = {
            "left": self.roi["left"],
            "top": self.roi["top"],
            "width": self.roi["width"],
            "height": self.roi["height"],
        }

        screenshot = self._sct.grab(monitor)
        # BGRA → RGB numpy array (zero-copy spirit: stays in memory)
        frame = np.array(screenshot, dtype=np.uint8)[:, :, :3]  # drop alpha
        frame = frame[:, :, ::-1]  # BGR → RGB
        return frame

    def has_changed(self, frame: np.ndarray) -> bool:
        """
        Compare *frame* to the previous capture using SSIM.
        Returns True if the content has changed enough to warrant OCR.
        """
        import cv2

        gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)

        if self._prev_gray is None:
            self._prev_gray = gray
            return True  # first frame always triggers

        # Ensure sizes match (in case ROI was resized)
        if self._prev_gray.shape != gray.shape:
            self._prev_gray = gray
            return True

        if ssim is not None:
            score = ssim(self._prev_gray, gray)
        else:
            # Fallback: simple pixel-diff ratio
            diff = np.abs(self._prev_gray.astype(int) - gray.astype(int))
            score = 1.0 - (np.count_nonzero(diff > 15) / diff.size)

        changed = score < self.diff_threshold
        if changed:
            self._prev_gray = gray
        return changed

    def capture_if_changed(self) -> Optional[np.ndarray]:
        """
        Convenience: capture + diff check in one call.
        Returns the frame if it changed, else None.
        """
        frame = self.capture()
        if frame is None:
            return None
        if self.has_changed(frame):
            return frame
        return None
