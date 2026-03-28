import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List
import numpy as np

@dataclass
class OcrResult:
    """Single recognized text block."""
    text: str
    confidence: float
    bbox: List[int]

@dataclass
class OcrOutput:
    """Full OCR output from one frame."""
    raw_texts: List[OcrResult] = field(default_factory=list)
    combined_text: str = ""
    avg_confidence: float = 0.0


class BaseOcrEngine(ABC):
    """
    Abstract base class for OCR engines (Strategy Pattern).
    """

    _NOISE_PATTERN = re.compile(
        r"[^\w\s\'\"\-\.\,\!\?\@\#\$\%\&\*\(\)\:\;/]",
        re.UNICODE,
    )

    def __init__(self, confidence_min: float = 0.6, lang: str = "eng"):
        self.confidence_min = confidence_min
        self.lang = lang

    @abstractmethod
    def extract(self, image: np.ndarray) -> OcrOutput:
        """
        Extract text from an image.
        Returns a structured OcrOutput.
        """
        pass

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
