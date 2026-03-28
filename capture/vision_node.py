"""
Palia-Link AI — Vision Node (The Scout)
Screen capture with visual-diff gating to minimize OCR calls.
"""

from typing import Optional, Tuple

import numpy as np

try:
    import mss
    import mss.tools
except ImportError:
    mss = None  # type: ignore

try:
    import cv2
except ImportError:
    cv2 = None  # type: ignore


class VisionNode:
    """Captures a screen region and fires only when the frame changes."""

    def __init__(
        self,
        roi: Optional[dict] = None,
        change_threshold: float = 0.01,
        min_text_density: float = 0.005,
        capture_fps: int = 3,
        anchor_pixel: Optional[dict] = None,
    ):
        """
        Args:
            roi: {"left": x, "top": y, "width": w, "height": h} or None.
            change_threshold: Minimum change ratio (0-1) to trigger OCR.
                              e.g. 0.01 = 1% of pixels must differ.
            min_text_density: Minimum ratio of text-like pixels (0-1).
                              Frames below this are treated as empty. 0.005 = 0.5%.
            capture_fps: Target captures per second.
        """
        self.roi = roi
        self.change_threshold = change_threshold
        self.min_text_density = min_text_density
        self.capture_interval = 1.0 / max(capture_fps, 1)
        self.anchor_pixel = anchor_pixel
        self._prev_gray: Optional[np.ndarray] = None
        self._sct: Optional[object] = None
        self._capture_fail_count: int = 0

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
        
        NOTE: We recreate the mss instance every call to avoid stale
        CGWindowList handles on macOS after app-focus changes.
        """
        if mss is None or self.roi is None:
            return None

        monitor = {
            "left": self.roi["left"],
            "top": self.roi["top"],
            "width": self.roi["width"],
            "height": self.roi["height"],
        }

        try:
            with mss.mss() as sct:
                screenshot = sct.grab(monitor)
            # BGRA → RGB numpy array
            frame = np.array(screenshot, dtype=np.uint8)[:, :, :3]  # drop alpha
            frame = frame[:, :, ::-1]  # BGR → RGB
            self._capture_fail_count = 0
            return frame
        except Exception:
            self._capture_fail_count += 1
            # After 3 consecutive failures, reset diff baseline so next
            # successful capture is guaranteed to trigger OCR.
            if self._capture_fail_count >= 3:
                self._prev_gray = None
            return None

    def has_changed(self, frame: np.ndarray) -> bool:
        """
        Compare *frame* to the previous capture using Adaptive Binary Mask + XOR.
        Returns True if the content has changed enough to warrant OCR.
        """
        if cv2 is None:
            # No OpenCV: always treat as changed
            return True

        gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)

        if self._prev_gray is None:
            self._prev_gray = gray
            return True  # first frame always triggers

        # Ensure sizes match (in case ROI was resized)
        if self._prev_gray.shape != gray.shape:
            self._prev_gray = gray
            return True

        # Adaptive Binary Mask: binarize text regions in both frames
        prev_bin = cv2.adaptiveThreshold(
            self._prev_gray, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY,
            blockSize=11, C=2,
        )
        curr_bin = cv2.adaptiveThreshold(
            gray, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY,
            blockSize=11, C=2,
        )

        # XOR to detect changed pixels
        diff = cv2.bitwise_xor(prev_bin, curr_bin)
        change_ratio = np.count_nonzero(diff) / diff.size

        changed = change_ratio > self.change_threshold
        if changed:
            self._prev_gray = gray
        return changed

    def _has_text(self, frame: np.ndarray) -> bool:
        """Reject frames with too few text-like pixels (Min-Density Filter)."""
        if cv2 is None:
            return True
        gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
        # BINARY_INV: dark text strokes → white, bright background → black
        binary = cv2.adaptiveThreshold(
            gray, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV,
            blockSize=11, C=2,
        )
        density = np.count_nonzero(binary) / binary.size
        return density >= self.min_text_density

    def _check_anchor(self) -> bool:
        """Check if the anchor pixel matches the expected color (Stability Gate)."""
        if not self.anchor_pixel or self._sct is None:
            return True  # Bypass if unconfigured

        # Parse anchor. Example: {"x": 100, "y": 200, "r": 20, "g": 20, "b": 20, "tolerance": 15}
        x = self.anchor_pixel.get("x", 0)
        y = self.anchor_pixel.get("y", 0)
        target_r = self.anchor_pixel.get("r", 0)
        target_g = self.anchor_pixel.get("g", 0)
        target_b = self.anchor_pixel.get("b", 0)
        tol = self.anchor_pixel.get("tolerance", 20)

        anchor_roi = {"left": x, "top": y, "width": 1, "height": 1}
        screenshot = self._sct.grab(anchor_roi)
        pixel = np.array(screenshot, dtype=np.uint8)[0, 0, :3]  # BGRA -> BGR
        pb, pg, pr = int(pixel[0]), int(pixel[1]), int(pixel[2])

        if abs(pr - target_r) <= tol and abs(pg - target_g) <= tol and abs(pb - target_b) <= tol:
            return True
        return False

    def capture_if_changed(self) -> Optional[np.ndarray]:
        """
        Convenience: capture + diff check.
        Returns the frame if it changed, else None.
        """
        # 1. Gate keeping: check anchor pixel
        if not self._check_anchor():
            return None

        # 2. Capture ROI
        frame = self.capture()
        if frame is None:
            return None

        # 3. Detect change
        if not self.has_changed(frame):
            return None

        return frame
