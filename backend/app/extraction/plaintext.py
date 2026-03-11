import chardet
from pathlib import Path
from app.extraction.base import ExtractionResult, ExtractedChunk

CHARDET_CONFIDENCE_THRESHOLD = 0.7
MIME_MAP = {
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".py": "text/x-python",
    ".js": "text/javascript",
    ".ts": "text/typescript",
    ".go": "text/x-go",
    ".rs": "text/x-rust",
    ".java": "text/x-java",
    ".c": "text/x-c",
    ".cpp": "text/x-c++",
    ".cs": "text/x-csharp",
}


class PlaintextExtractor:
    def extract(self, path: Path) -> ExtractionResult:
        raw = path.read_bytes()
        detected = chardet.detect(raw)
        encoding = detected.get("encoding") or "utf-8"
        confidence = detected.get("confidence") or 0.0
        if confidence < CHARDET_CONFIDENCE_THRESHOLD:
            text = raw.decode("utf-8", errors="replace")
        else:
            try:
                text = raw.decode(encoding)
            except (UnicodeDecodeError, LookupError):
                text = raw.decode("utf-8", errors="replace")
        mime = MIME_MAP.get(path.suffix.lower(), "text/plain")
        chunk = ExtractedChunk(text=text, chunk_index=0, metadata={})
        return ExtractionResult(
            file_path=path,
            mime_type=mime,
            chunks=[chunk],
        )
