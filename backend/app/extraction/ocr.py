"""
OCRService — Surya GPU primary with pytesseract CPU fallback.

Surya is imported lazily to avoid slow startup when GPU is not needed.
RECOGNITION_BATCH_SIZE and DETECTOR_BATCH_SIZE are set before any Surya import.
"""
import os

import pytesseract
from PIL import Image

os.environ.setdefault("RECOGNITION_BATCH_SIZE", "100")
os.environ.setdefault("DETECTOR_BATCH_SIZE", "16")


class OCRService:
    def __init__(self, prefer_gpu: bool = True):
        self.prefer_gpu = prefer_gpu
        self._surya_loaded = False
        self._recognition_predictor = None
        self._detection_predictor = None

    def _load_surya(self):
        from surya.recognition import RecognitionPredictor
        from surya.detection import DetectionPredictor

        self._recognition_predictor = RecognitionPredictor()
        self._detection_predictor = DetectionPredictor()
        self._surya_loaded = True

    def ocr_image(self, image: Image.Image) -> str:
        if self.prefer_gpu:
            try:
                if not self._surya_loaded:
                    self._load_surya()
                results = self._recognition_predictor(
                    [image], det_predictor=self._detection_predictor
                )
                return " ".join(
                    line.text for result in results for line in result.text_lines
                )
            except Exception:
                pass
        return pytesseract.image_to_string(image)

    def ocr_page(self, page) -> str:
        """Convert a pymupdf page to PIL image at 300 DPI, then OCR it."""
        pix = page.get_pixmap(dpi=300)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        return self.ocr_image(img)
