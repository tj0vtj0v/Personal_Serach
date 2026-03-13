"""
ExtractorDispatcher — single entry point for all file-type extraction.
Phase 12 (indexer) calls dispatcher.extract(path) without knowing the file type.
"""
from pathlib import Path
from app.extraction.base import ExtractionResult
from app.extraction.pdf import PDFExtractor
from app.extraction.office import OfficeExtractor
from app.extraction.plaintext import PlaintextExtractor
from app.extraction.ocr import OCRService
from app.extraction.image import ImageExtractor, VideoStubExtractor, IMAGE_EXTENSIONS, VIDEO_EXTENSIONS

# Extension to extractor kind mapping
_PDF_EXTENSIONS = {".pdf"}
_OFFICE_EXTENSIONS = {".docx", ".xlsx", ".pptx"}
_TEXT_EXTENSIONS = {
    ".txt", ".md", ".rst",
    ".py", ".js", ".ts", ".go", ".rs", ".java",
    ".c", ".cpp", ".cs", ".rb", ".php", ".swift",
    ".kt", ".sh", ".bash", ".yaml", ".yml", ".toml",
    ".json", ".xml", ".html", ".css",
}


class ExtractorDispatcher:
    """Routes extraction to the correct extractor by file extension."""

    def __init__(self, prefer_gpu: bool = True):
        self._pdf = PDFExtractor()
        self._office = OfficeExtractor()
        self._plaintext = PlaintextExtractor()
        self._ocr = OCRService(prefer_gpu=prefer_gpu)
        self._image = ImageExtractor()
        self._video = VideoStubExtractor()

    def extract(self, path: Path) -> ExtractionResult:
        """
        Extract text and images from a file.
        Returns ExtractionResult.error (non-empty string) for unsupported types — never raises.
        """
        suffix = path.suffix.lower()

        if suffix in _PDF_EXTENSIONS:
            return self._pdf.extract(path, ocr_service=self._ocr)

        if suffix in _OFFICE_EXTENSIONS:
            return self._office.extract(path)

        if suffix in _TEXT_EXTENSIONS:
            return self._plaintext.extract(path)

        if suffix in IMAGE_EXTENSIONS:
            return self._image.extract(path)

        if suffix in VIDEO_EXTENSIONS:
            return self._video.extract(path)

        # Unsupported — return graceful error, never raise
        return ExtractionResult(
            file_path=path,
            mime_type="application/octet-stream",
            error=f"Unsupported file type: {suffix!r}",
        )
