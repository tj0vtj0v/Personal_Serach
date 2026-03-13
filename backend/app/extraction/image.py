"""
ImageExtractor and VideoStubExtractor — Phase 14 (EXTR-06, EXTR-07).

These extractors return empty-chunk ExtractionResults so the ExtractorDispatcher
does not error on image/video files. The actual CLIP embedding and keyframe
extraction is handled by CLIPPipeline in IndexerService (Plan 04).

Decision: GIF is treated as a single-frame still image (not video).
          Animated GIF keyframing is out of scope (REQUIREMENTS.md).
"""
import mimetypes
from pathlib import Path

from app.extraction.base import ExtractionResult

# Standalone image extensions routed to ImageExtractor
IMAGE_EXTENSIONS: frozenset[str] = frozenset({
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".tiff", ".tif", ".bmp",
})

# Video extensions routed to VideoStubExtractor
VIDEO_EXTENSIONS: frozenset[str] = frozenset({
    ".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv",
})


class ImageExtractor:
    """Returns ExtractionResult with correct image MIME type and empty chunks.

    CLIPPipeline (indexer) handles the actual embedding downstream.
    """

    def extract(self, path: Path) -> ExtractionResult:
        mime_type, _ = mimetypes.guess_type(str(path))
        if not mime_type or not mime_type.startswith("image/"):
            # Fallback for extensions mimetypes doesn't know
            mime_type = f"image/{path.suffix.lstrip('.').lower()}"
        return ExtractionResult(
            file_path=path,
            mime_type=mime_type,
            chunks=[],
        )


class VideoStubExtractor:
    """Returns ExtractionResult with correct video MIME type and empty chunks.

    CLIPPipeline + VideoKeyframeExtractor (indexer) handle keyframe extraction downstream.
    Videos longer than 10 minutes are skipped at the CLIPPipeline level.
    """

    def extract(self, path: Path) -> ExtractionResult:
        mime_type, _ = mimetypes.guess_type(str(path))
        if not mime_type or not mime_type.startswith("video/"):
            mime_type = f"video/{path.suffix.lstrip('.').lower()}"
        return ExtractionResult(
            file_path=path,
            mime_type=mime_type,
            chunks=[],
        )
