"""
PDF text and image extractor.

Uses PyMuPDF for text layer extraction and embedded image extraction.
Applies quality-gated OCR: if quality score < 0.4, delegates to OCRService.
"""
from pathlib import Path
from typing import Optional

import pymupdf

from app.extraction.base import ExtractionResult, ExtractedChunk, ImageItem
from app.extraction.quality import pdf_text_quality


class PDFExtractor:
    """Extract text and images from PDF files."""

    def extract(
        self,
        path: Path,
        ocr_service: Optional[object] = None,
    ) -> ExtractionResult:
        """
        Extract text and embedded images from a PDF file.

        Args:
            path: Path to the PDF file.
            ocr_service: Optional OCRService instance. When provided, pages with
                         quality score < 0.4 are passed to ocr_service.ocr_page().

        Returns:
            ExtractionResult with one ExtractedChunk per page and all embedded
            ImageItem objects collected across all pages.
        """
        chunks: list[ExtractedChunk] = []
        images: list[ImageItem] = []
        ocr_used = False

        with pymupdf.open(path) as doc:
            for page_num, page in enumerate(doc):
                text = page.get_text("text")
                score = pdf_text_quality(page, text)

                if score < 0.4 and ocr_service is not None:
                    text = ocr_service.ocr_page(page)
                    ocr_used = True

                chunks.append(
                    ExtractedChunk(
                        text=text,
                        chunk_index=page_num,
                        metadata={"page": page_num + 1, "quality_score": score},
                    )
                )

                # Extract embedded images — deduplicate by xref within each page
                seen_xrefs: set[int] = set()
                for img_info in page.get_images(full=True):
                    xref = img_info[0]
                    if xref in seen_xrefs:
                        continue
                    seen_xrefs.add(xref)
                    img_data = doc.extract_image(xref)
                    images.append(
                        ImageItem(
                            data=img_data["image"],
                            ext=img_data["ext"],
                            source_page=page_num + 1,
                            source_shape=None,
                        )
                    )

        return ExtractionResult(
            file_path=path,
            mime_type="application/pdf",
            chunks=chunks,
            extracted_images=images,
            ocr_used=ocr_used,
        )
