import os
from datetime import datetime
from common.datatypes import DocumentData
from ingestion.extractors import PDFExtractor, DocxExtractor

class DataIngestor:
    """
    Main orchestration class for document ingestion.
    Uses the Strategy Pattern to select the correct extractor based on file extension.
    """
    def __init__(self):
        # Register available extraction strategies
        self.extractors = {
            ".pdf": PDFExtractor(),
            ".docx": DocxExtractor()
        }

    def ingest(self, source_path: str) -> list[DocumentData]:
        """
        Main method to process a file and convert it into a list of normalized objects.
        Each page (for PDFs) or section (for DOCX) is treated as a separate DocumentData entry in the returned list
        with associated metadata.
        """
        # Validate that the file actually exists
        if not os.path.exists(source_path):
            raise FileNotFoundError(f"The file {source_path} does not exist.")

        # Identify file type and check for support
        ext = os.path.splitext(source_path)[1].lower()
        if ext not in self.extractors:
            raise ValueError(f"File type {ext} is not supported. Allowed: {list(self.extractors.keys())}")

        # Capture the actual filesystem timestamp for incremental indexing logic
        # Examples: If the file was modified after the last indexing run, it should be reprocessed; otherwise, it can be skipped.
        mtime = datetime.fromtimestamp(os.path.getmtime(source_path))
        
        # Select the appropriate strategy
        extractor = self.extractors[ext]
        
        # Execute the extraction, normalize the text and return the resulting list of DocumentData
        return extractor.extract(source_path, mtime)