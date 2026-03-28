import numpy as np
from typing import List

try:
    import cv2
except ImportError:
    cv2 = None

try:
    import pytesseract
except ImportError:
    pytesseract = None

from .base import BaseOcrEngine, OcrOutput, OcrResult

class TesseractEngine(BaseOcrEngine):
    """
    OCR Strategy using pytesseract.
    """

    def __init__(self, confidence_min: float = 0.6, lang: str = "eng"):
        super().__init__(confidence_min, lang)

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

    def extract(self, image: np.ndarray) -> OcrOutput:
        """Run text extraction using Tesseract."""
        if pytesseract is None:
            return OcrOutput()

        preprocessed = self.preprocess(image)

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

            if conf >= self.confidence_min:
                cleaned = self._clean_text(text)
                # Need to verify cleaned length or content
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
