import os
import fitz
from datetime import datetime
from common.datatypes import DocumentData
from ingestion.text_normalizer import TextNormalizer
from .base_extractor import BaseExtractor

class PDFExtractor(BaseExtractor):
    """
    Extractor specialized in PDF files. 
    Processes the document page by page to preserve location metadata.
    """
    def extract(self, file_path: str, mtime: datetime) -> list[DocumentData]:
        """Extracts text from a PDF file, normalizes it, and packages it into DocumentData objects.
        Each page is treated as a separate DocumentData entry with metadata about its position in the document.
        """
        documents = []
        doc = fitz.open(file_path)
        file_name = os.path.basename(file_path)

        for page_num, page in enumerate(doc):
            # Extract raw text from the current page
            raw_text = page.get_text()
            # Clean and normalize the text for downstream processing
            clean_text = TextNormalizer.normalize(raw_text)

            if clean_text:  # Skip empty pages to avoid noise in the index
                documents.append(DocumentData(
                    file_path=file_path,
                    content=clean_text,
                    last_modified_at=mtime,
                    metadata={
                        "file_name": file_name,
                        "file_type": "pdf",
                        "page_number": page_num + 1,
                        "total_pages": len(doc)
                    }
                ))
        doc.close()
        return documents