"""Tests for OCRService — EXTR-04."""
import pytest


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-05")
def test_ocr_service_surya_called_when_gpu_preferred():
    """EXTR-04: With prefer_gpu=True, Surya predictors are invoked."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-05")
def test_ocr_service_tesseract_fallback_on_surya_error():
    """EXTR-04: When Surya raises exception, pytesseract fallback returns text."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-05")
def test_ocr_service_cpu_mode_skips_surya():
    """EXTR-04: With prefer_gpu=False, pytesseract called directly without Surya."""
    ...
