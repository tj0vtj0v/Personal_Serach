"""
PDF text quality heuristic.

Returns a score 0.0–1.0 estimating how much readable text was extracted from a page.
Threshold < 0.4 triggers OCR in PDFExtractor.
"""


def pdf_text_quality(page, text: str) -> float:
    """
    Estimate text extraction quality for a PDF page.

    Returns 0.0 (no text / scanned) to 1.0 (dense text page).
    Threshold < 0.4 triggers OCR.

    Args:
        page: A PyMuPDF page object (used for its rect dimensions).
        text: The text extracted from the page via page.get_text("text").

    Returns:
        float: Quality score between 0.0 and 1.0 (inclusive).
    """
    char_count = len(text.strip())
    if char_count == 0:
        return 0.0
    if char_count < 10:
        return 0.0

    # Estimate expected characters: average prose = ~2500 chars/A4 page
    # Use page area in points² as proxy (1pt = 1/72 inch)
    rect = page.rect
    page_area_pt2 = rect.width * rect.height
    # A4 page ≈ 595 × 842 = 501,190 pt²; typical text fills ~60% at ~2500 chars
    # Normalise so a full-text A4 ≈ 1.0
    expected = (page_area_pt2 / 501_190) * 2500
    raw_score = char_count / max(expected, 1)
    return min(raw_score, 1.0)
