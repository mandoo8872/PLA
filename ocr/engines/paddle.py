import logging
import numpy as np
from typing import List

try:
    from paddleocr import PaddleOCR
    # Suppress verbose paddle logging
    logging.getLogger("ppocr").setLevel(logging.ERROR)
except ImportError:
    PaddleOCR = None

from .base import BaseOcrEngine, OcrOutput, OcrResult

class PaddleEngine(BaseOcrEngine):
    """
    OCR Strategy using PaddleOCR.
    """

    def __init__(self, confidence_min: float = 0.6, lang: str = "eng"):
        super().__init__(confidence_min, lang)
        self._paddle = None

        if PaddleOCR is not None:
            # Paddle uses 'korean' or 'en' typically
            paddle_lang = "korean" if self.lang in ["kor", "korean"] else "en"
            self._paddle = PaddleOCR(use_angle_cls=False, lang=paddle_lang, show_log=False)
        else:
            print("⚠️ PaddleOCR is not installed. Engine will return empty results.")

    def extract(self, image: np.ndarray) -> OcrOutput:
        """Run text extraction using PaddleOCR."""
        if self._paddle is None:
            return OcrOutput()

        # Passed image is already a numpy array (RGB) typically
        try:
            result = self._paddle.ocr(image, cls=False)
        except Exception:
            return OcrOutput()

        if not result or not result[0]:
            return OcrOutput()

        blocks: List[OcrResult] = []
        for line in result[0]:
            box, (text, conf) = line
            # conf is already 0.0 - 1.0 mostly
            if conf >= self.confidence_min and text:
                cleaned = self._clean_text(text)
                if cleaned:
                    # box is [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]
                    x_coords = [p[0] for p in box]
                    y_coords = [p[1] for p in box]
                    left = int(min(x_coords))
                    top = int(min(y_coords))
                    width = int(max(x_coords) - left)
                    height = int(max(y_coords) - top)
                    
                    blocks.append(OcrResult(
                        text=cleaned,
                        confidence=float(conf),
                        bbox=[left, top, width, height]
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
