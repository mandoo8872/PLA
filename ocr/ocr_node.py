"""
Palia-Link AI — OCR Node (The Reader)
Image preprocessing + Tesseract text extraction.
"""

import re
from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np

try:
    import cv2
except ImportError:
    cv2 = None  # type: ignore

try:
    import pytesseract
except ImportError:
    pytesseract = None  # type: ignore


@dataclass
class OcrResult:
    """Single recognized text block."""
    text: str
    confidence: float
    bbox: Optional[List[int]] = None


@dataclass
class OcrOutput:
    """Full OCR output from one frame."""
    raw_texts: List[OcrResult] = field(default_factory=list)
    combined_text: str = ""
    avg_confidence: float = 0.0


class OcrNode:
    """Preprocesses a captured frame and extracts text via Tesseract."""

    def __init__(self, confidence_min: float = 0.6, lang: str = "eng"):
        self.confidence_min = confidence_min
        self.lang = lang

    # ------------------------------------------------------------------
    # Image Preprocessing
    # ------------------------------------------------------------------

    @staticmethod
    def preprocess(image: np.ndarray) -> np.ndarray:
        """
        Prepare a captured game screenshot for OCR.
        Steps: grayscale → contrast boost → binarization → denoise.
        """
        if cv2 is None:
            return image

        # 1) Grayscale
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        else:
            gray = image

        # 2) Contrast boost (CLAHE)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)

        # 3) Adaptive binarization (handles varying game backgrounds)
        binary = cv2.adaptiveThreshold(
            enhanced, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            blockSize=11,
            C=2,
        )

        # 4) Light denoise
        denoised = cv2.fastNlMeansDenoising(binary, h=10)

        return denoised

    # ------------------------------------------------------------------
    # Text Extraction
    # ------------------------------------------------------------------

    def extract(self, image: np.ndarray) -> OcrOutput:
        """
        Run OCR on a frame. Returns structured OcrOutput.
        """
        if pytesseract is None:
            return OcrOutput()

        preprocessed = self.preprocess(image)

        # Use Tesseract with detailed output (word-level data)
        try:
            data = pytesseract.image_to_data(
                preprocessed,
                lang=self.lang,
                output_type=pytesseract.Output.DICT,
            )
        except Exception:
            return OcrOutput()

        blocks: List[OcrResult] = []
        n = len(data["text"])
        for i in range(n):
            text = data["text"][i].strip()
            try:
                conf = float(data["conf"][i]) / 100.0  # normalize to 0-1
            except (ValueError, TypeError):
                continue

            if conf >= self.confidence_min and text:
                cleaned = self._clean_text(text)
                if cleaned:
                    blocks.append(OcrResult(
                        text=cleaned,
                        confidence=conf,
                        bbox=[
                            data["left"][i], data["top"][i],
                            data["width"][i], data["height"][i],
                        ],
                    ))

        if not blocks:
            return OcrOutput()

        combined = " ".join(b.text for b in blocks)
        avg_conf = sum(b.confidence for b in blocks) / len(blocks)

        return OcrOutput(
            raw_texts=blocks,
            combined_text=combined,
            avg_confidence=avg_conf,
        )

    # ------------------------------------------------------------------
    # Text Cleaning
    # ------------------------------------------------------------------

    _NOISE_PATTERN = re.compile(
        r"[^\w\s\'\"\-\.\,\!\?\@\#\$\%\&\*\(\)\:\;/]",
        re.UNICODE,
    )

    @classmethod
    def _clean_text(cls, text: str) -> str:
        """Remove emoji, stray symbols, and excessive whitespace."""
        # Remove emoji and non-standard chars
        text = cls._NOISE_PATTERN.sub("", text)
        # Collapse whitespace
        text = re.sub(r"\s+", " ", text).strip()
        # Skip very short garbage
        if len(text) < 2:
            return ""
        return text
