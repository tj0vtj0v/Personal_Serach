"""Tests for OCRService — EXTR-04."""
import pytest
from PIL import Image
from unittest.mock import MagicMock, patch


def test_ocr_service_surya_called_when_gpu_preferred():
    """EXTR-04: With prefer_gpu=True, Surya predictors are invoked."""
    from app.extraction.ocr import OCRService

    mock_result = MagicMock()
    mock_line = MagicMock()
    mock_line.text = "surya text"
    mock_result.text_lines = [mock_line]
    mock_recognition = MagicMock(return_value=[mock_result])
    mock_detection = MagicMock()

    def fake_load_surya(self):
        self._recognition_predictor = mock_recognition
        self._detection_predictor = mock_detection
        self._surya_loaded = True

    with patch.object(OCRService, "_load_surya", fake_load_surya):
        svc = OCRService(prefer_gpu=True)
        result = svc.ocr_image(Image.new("RGB", (100, 100)))

    assert result == "surya text"


def test_ocr_service_tesseract_fallback_on_surya_error():
    """EXTR-04: When Surya raises exception, pytesseract fallback returns text."""
    from app.extraction.ocr import OCRService

    def fake_load_surya_raise(self):
        raise RuntimeError("CUDA unavailable")

    with patch.object(OCRService, "_load_surya", fake_load_surya_raise):
        with patch("app.extraction.ocr.pytesseract.image_to_string", return_value="tesseract text"):
            svc = OCRService(prefer_gpu=True)
            result = svc.ocr_image(Image.new("RGB", (100, 100)))

    assert result == "tesseract text"


def test_ocr_service_cpu_mode_skips_surya():
    """EXTR-04: With prefer_gpu=False, pytesseract called directly without Surya."""
    from app.extraction.ocr import OCRService

    with patch("app.extraction.ocr.pytesseract.image_to_string", return_value="cpu text"):
        with patch.object(OCRService, "_load_surya") as mock_load:
            svc = OCRService(prefer_gpu=False)
            result = svc.ocr_image(Image.new("RGB", (100, 100)))

    assert result == "cpu text"
    mock_load.assert_not_called()
