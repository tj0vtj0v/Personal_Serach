"""
Extraction base types.
All extractor classes return ExtractionResult. Phase 12 (indexer) depends on this contract.
"""
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ExtractedChunk:
    text: str
    chunk_index: int
    metadata: dict  # {"page": 1, "slide": 2, "row_start": 10, "language": "python", etc.}


@dataclass
class ImageItem:
    data: bytes
    ext: str             # "jpeg", "png", "bmp", etc.
    source_page: int | None
    source_shape: str | None


@dataclass
class ExtractionResult:
    file_path: Path
    mime_type: str
    chunks: list[ExtractedChunk] = field(default_factory=list)
    extracted_images: list[ImageItem] = field(default_factory=list)
    quality_score: float | None = None  # PDF pages only
    ocr_used: bool = False
    error: str | None = None
