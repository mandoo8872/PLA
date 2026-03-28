"""
Palia-Link AI — OCR Node (The Reader)
Factory and Configurator for OCR Strategy Engines.
"""

from typing import Optional
import numpy as np

from .engines.base import BaseOcrEngine, OcrOutput, OcrResult
from .engines.tesseract import TesseractEngine
from .engines.paddle import PaddleEngine

class OcrNode:
    """
    Acts as a Context/Strategy-holder that delegates image extraction
    to the configured OCR engine (Tesseract or PaddleOCR).
    """

    def __init__(self, confidence_min: float = 0.6, lang: str = "eng", engine: str = "tesseract"):
        self.confidence_min = confidence_min
        self.lang = lang
        self.engine_name = engine.lower()
        
        self.engine: BaseOcrEngine
        
        if self.engine_name == "paddleocr":
            try:
                import paddleocr
                self.engine = PaddleEngine(confidence_min=self.confidence_min, lang=self.lang)
            except ImportError:
                print("⚠️ PaddleOCR is not installed. Falling back to Tesseract.")
                self.engine = TesseractEngine(confidence_min=self.confidence_min, lang=self.lang)
        else:
            self.engine = TesseractEngine(confidence_min=self.confidence_min, lang=self.lang)

    def extract(self, image: np.ndarray) -> OcrOutput:
        """
        Run OCR on a frame using the selected engine.
        Returns structured OcrOutput.
        """
        return self.engine.extract(image)
