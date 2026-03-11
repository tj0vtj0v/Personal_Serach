# Phase 11: Content Extraction Engine - Research

**Researched:** 2026-03-11
**Domain:** Document text extraction, OCR, file-type-aware chunking
**Confidence:** HIGH

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| EXTR-01 | System can extract text from PDF files (including embedded images extracted separately) | PyMuPDF 1.27.2 `page.get_text()` + `page.get_images()` + `doc.extract_image(xref)` |
| EXTR-02 | System can extract text from DOCX, XLSX, and PPTX files | python-docx paragraphs; openpyxl `iter_rows(values_only=True)`; python-pptx slide shapes |
| EXTR-03 | System can extract text from plain text, Markdown, and code files | Python `pathlib.Path.read_text()` with encoding detection; no external library needed |
| EXTR-04 | System can OCR images and scanned PDFs (Surya GPU primary, Tesseract CPU fallback); triggers OCR for text-layer PDFs with quality score below 0.4 | Surya 0.17.1 `RecognitionPredictor`; pytesseract fallback; quality score = chars_extracted / estimated_chars_from_page_area |
| EXTR-05 | System applies file-type-aware chunking (PDF by page/section, code by function, XLSX by row group, PPTX slide-per-chunk, prose by 512-token recursive split) | `langchain-text-splitters` 1.1.1 `RecursiveCharacterTextSplitter` + `from_language()`; XLSX/PPTX chunked natively |
</phase_requirements>

---

## Summary

Phase 11 builds the extraction layer that every downstream phase (12 indexing, 13 search) consumes. The work falls into three independent axes: (1) file-type text extraction (PDF, DOCX, XLSX, PPTX, TXT/code), (2) OCR for image-heavy or scanned content, and (3) file-type-aware chunking that produces the final text units the embedding model will encode.

The standard stack is mature and well-supported. PyMuPDF 1.27.2 handles PDFs (text layer + embedded image extraction). python-docx, openpyxl, and python-pptx handle Office formats. Surya 0.17.1 provides GPU-accelerated OCR with pytesseract as the CPU fallback. langchain-text-splitters 1.1.1 covers prose and code chunking. The key design insight is that the quality gate (quality score < 0.4) routes to OCR — this score must be computed via a simple heuristic (extracted chars vs. expected chars from page area) because PyMuPDF provides no built-in quality metric.

The extracted output contract for downstream phases is a dataclass with fields: `file_path`, `mime_type`, `chunks: list[ExtractedChunk]`, and `extracted_images: list[ImageItem]`. Images extracted from documents (PDFs, DOCX, PPTX) are returned separately and passed to Phase 14 for CLIP embedding — Phase 11 does not embed them.

**Primary recommendation:** Build a thin `ExtractorDispatcher` that routes by file extension to typed extractor classes. Each extractor returns a standardized `ExtractionResult`. OCR is invoked as a post-step by the PDF extractor when the quality score is below threshold. Keep all extraction logic in `backend/app/extraction/` as a standalone module with no FastAPI dependency — the indexer (Phase 12) calls it directly.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| PyMuPDF | 1.27.2 | PDF text, page-level extraction, embedded image extraction | De-facto standard for high-performance Python PDF processing; faster than pdfminer; native image xref access |
| python-docx | 1.x | DOCX text extraction per paragraph | Official python-openxml library; stable API for paragraphs, tables, inline shapes |
| openpyxl | 3.x | XLSX row iteration | Official Excel library; `iter_rows(read_only=True, values_only=True)` avoids loading full workbook into memory |
| python-pptx | 1.0.0 | PPTX slide-by-slide text + image extraction | Official python-openxml library; slide shape iteration covers text frames and pictures |
| surya-ocr | 0.17.1 | GPU-accelerated OCR for images and scanned PDFs | Best open-source GPU OCR in 2026; 90+ language support; 10–20x GPU vs CPU speedup |
| pytesseract | 0.3.x | CPU-only OCR fallback when Surya/GPU unavailable | Battle-tested, zero GPU dependency, widely deployed |
| langchain-text-splitters | 1.1.1 | Prose chunking (512-token recursive split) and language-aware code chunking | Maintained, token-aware, supports `from_language()` for 20+ code languages |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| chardet | 5.x | Encoding detection for plain text files | Use for TXT/log files where encoding is unknown; fallback to UTF-8 if chardet fails |
| Pillow (PIL) | 11.x | Image format conversion before feeding to Surya/Tesseract | Required when Surya receives raw bytes from PDF xref |
| tiktoken | 0.7.x | Token counting for chunk size validation | Use to verify chunks stay within 512-token target |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| PyMuPDF | pdfminer.six | pdfminer slower, no image extraction, no Tesseract integration |
| PyMuPDF | pypdf | pypdf has limited image extraction; less maintained |
| surya-ocr | EasyOCR | EasyOCR slower GPU utilization; Surya more accurate on documents |
| langchain-text-splitters | custom splitter | hand-rolling recursive split with token counting is error-prone |
| openpyxl | pandas read_excel | pandas pulls in heavy dependency; openpyxl is the underlying engine anyway |

**Installation:**
```bash
# Core extraction
uv add pymupdf python-docx openpyxl python-pptx
# OCR
uv add surya-ocr pytesseract pillow
# Chunking
uv add langchain-text-splitters
# Supporting
uv add chardet tiktoken
```

---

## Architecture Patterns

### Recommended Project Structure

```
backend/app/extraction/
├── __init__.py              # exports: ExtractorDispatcher, ExtractionResult
├── base.py                  # ExtractionResult, ExtractedChunk, ImageItem dataclasses
├── dispatcher.py            # ExtractorDispatcher — routes by extension to extractor
├── pdf.py                   # PDFExtractor — text layer + quality gate + image extraction
├── office.py                # OfficeExtractor — DOCX / XLSX / PPTX
├── plaintext.py             # PlaintextExtractor — TXT, MD, code files
├── ocr.py                   # OCRService — Surya primary, pytesseract fallback
├── chunking.py              # ChunkingService — routes by file type to correct strategy
└── quality.py               # pdf_text_quality() heuristic function
```

### Pattern 1: ExtractorDispatcher routing

**What:** Single entry point that dispatches to the correct typed extractor based on file suffix.
**When to use:** Always — the indexer calls `dispatcher.extract(path)` without knowing the file type.

```python
# Source: project design, based on Phase 10 provider pattern
from pathlib import Path
from app.extraction.base import ExtractionResult

EXTENSION_MAP: dict[str, str] = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".xlsx": "xlsx",
    ".pptx": "pptx",
    ".txt": "plaintext",
    ".md": "plaintext",
    # code extensions → "code"
    ".py": "code",  ".js": "code",  ".ts": "code",
    ".go": "code",  ".rs": "code",  ".java": "code",
    ".c": "code",   ".cpp": "code", ".cs": "code",
}

class ExtractorDispatcher:
    def extract(self, path: Path) -> ExtractionResult:
        kind = EXTENSION_MAP.get(path.suffix.lower(), "plaintext")
        return self._extractors[kind].extract(path)
```

### Pattern 2: ExtractionResult contract (downstream interface)

**What:** Standardized output dataclass that all extractors produce. Phase 12 (indexer) depends on this contract.
**When to use:** All extractors must return this — never return raw strings.

```python
# Source: project design
from dataclasses import dataclass, field
from pathlib import Path

@dataclass
class ExtractedChunk:
    text: str
    chunk_index: int
    metadata: dict  # {"page": 1, "slide": 2, "row_start": 10, etc.}

@dataclass
class ImageItem:
    data: bytes
    ext: str          # "jpeg", "png", etc.
    source_page: int | None
    source_shape: str | None

@dataclass
class ExtractionResult:
    file_path: Path
    mime_type: str
    chunks: list[ExtractedChunk] = field(default_factory=list)
    extracted_images: list[ImageItem] = field(default_factory=list)
    quality_score: float | None = None   # PDF pages only
    ocr_used: bool = False
    error: str | None = None
```

### Pattern 3: PDF extraction with quality gate

**What:** Extract text layer; compute quality score; if score < 0.4, fall back to OCR.
**When to use:** Every PDF file.

```python
# Source: PyMuPDF 1.27.2 official docs + project quality gate requirement
import pymupdf  # new import name (fitz still works as alias)

def extract_pdf(path: Path, ocr_service: OCRService) -> ExtractionResult:
    chunks = []
    images = []
    with pymupdf.open(path) as doc:  # CRITICAL: always use context manager
        for page_num, page in enumerate(doc):
            text = page.get_text("text")
            score = pdf_text_quality(page, text)
            if score < 0.4:
                text = ocr_service.ocr_page(page)
                ocr_used = True
            chunks.append(ExtractedChunk(
                text=text,
                chunk_index=page_num,
                metadata={"page": page_num + 1, "quality_score": score},
            ))
            # Extract embedded images
            for img_info in page.get_images(full=True):
                xref = img_info[0]
                img_data = doc.extract_image(xref)
                images.append(ImageItem(
                    data=img_data["image"],
                    ext=img_data["ext"],
                    source_page=page_num + 1,
                    source_shape=None,
                ))
    return ExtractionResult(file_path=path, mime_type="application/pdf",
                            chunks=chunks, extracted_images=images)
```

### Pattern 4: PDF text quality heuristic

**What:** Score 0.0–1.0 estimating how much readable text was extracted from a page.
**When to use:** Called for every PDF page before deciding on OCR.

```python
# Source: custom heuristic based on PyMuPDF page dimensions
def pdf_text_quality(page, text: str) -> float:
    """
    Estimate text extraction quality for a PDF page.
    Returns 0.0 (no text / scanned) to 1.0 (dense text page).
    Threshold < 0.4 triggers OCR.
    """
    char_count = len(text.strip())
    if char_count == 0:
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
```

**Note:** The 0.4 threshold is specified in REQUIREMENTS.md (EXTR-04). The heuristic above is a reasonable implementation; projects like `hypothesis/pdf-text-quality` use IoU of OCR vs text-layer bounding boxes, but that requires running OCR first (defeating the purpose). Character-density heuristic is the correct approach for a pre-OCR gate.

### Pattern 5: Surya OCR with Tesseract fallback

**What:** Try Surya (GPU); catch OOM or missing-GPU error; fall back to pytesseract (CPU).
**When to use:** For pages where quality score < 0.4 and for standalone image files.

```python
# Source: Surya 0.17.1 API (pypi.org/project/surya-ocr/) + pytesseract docs
import os
from PIL import Image

os.environ.setdefault("RECOGNITION_BATCH_SIZE", "100")  # RTX 4070 safe with embedding model resident
os.environ.setdefault("DETECTOR_BATCH_SIZE", "16")

class OCRService:
    def __init__(self, prefer_gpu: bool = True):
        self._prefer_gpu = prefer_gpu
        self._surya_loaded = False
        self._recognition_predictor = None
        self._detection_predictor = None

    def _load_surya(self):
        if not self._surya_loaded:
            from surya.recognition import RecognitionPredictor
            from surya.detection import DetectionPredictor
            self._recognition_predictor = RecognitionPredictor()
            self._detection_predictor = DetectionPredictor()
            self._surya_loaded = True

    def ocr_image(self, image: Image.Image) -> str:
        if self._prefer_gpu:
            try:
                self._load_surya()
                results = self._recognition_predictor(
                    [image], det_predictor=self._detection_predictor
                )
                return " ".join(
                    line.text for result in results for line in result.text_lines
                )
            except Exception:
                pass  # fall through to Tesseract
        import pytesseract
        return pytesseract.image_to_string(image)

    def ocr_page(self, page) -> str:
        """OCR a PyMuPDF page object."""
        pix = page.get_pixmap(dpi=300)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        return self.ocr_image(img)
```

### Pattern 6: PPTX slide-per-chunk extraction

**What:** One `ExtractedChunk` per slide; all text from shapes on that slide is concatenated.
**When to use:** PPTX files only.

```python
# Source: python-pptx 1.0.0 official docs
from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER

def extract_pptx(path: Path) -> ExtractionResult:
    prs = Presentation(path)
    chunks = []
    images = []
    for slide_num, slide in enumerate(prs.slides):
        texts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    line = " ".join(run.text for run in para.runs).strip()
                    if line:
                        texts.append(line)
            if shape.shape_type == 13:  # MSO_SHAPE_TYPE.PICTURE
                image_blob = shape.image.blob
                images.append(ImageItem(
                    data=image_blob, ext=shape.image.ext,
                    source_page=slide_num + 1, source_shape=shape.name,
                ))
        chunks.append(ExtractedChunk(
            text="\n".join(texts),
            chunk_index=slide_num,
            metadata={"slide": slide_num + 1},
        ))
    return ExtractionResult(file_path=path, mime_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                            chunks=chunks, extracted_images=images)
```

### Pattern 7: XLSX row-group chunking

**What:** Group rows into chunks of N rows (default: 100); each chunk is a TSV-style string.
**When to use:** XLSX files only.

```python
# Source: openpyxl docs — iter_rows(read_only=True, values_only=True)
import openpyxl

XLSX_ROWS_PER_CHUNK = 100

def extract_xlsx(path: Path) -> ExtractionResult:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    chunks = []
    chunk_idx = 0
    for sheet in wb.worksheets:
        row_buffer = []
        row_start = 1
        for row_num, row in enumerate(sheet.iter_rows(values_only=True), start=1):
            cells = [str(c) if c is not None else "" for c in row]
            row_buffer.append("\t".join(cells))
            if len(row_buffer) >= XLSX_ROWS_PER_CHUNK:
                chunks.append(ExtractedChunk(
                    text="\n".join(row_buffer),
                    chunk_index=chunk_idx,
                    metadata={"sheet": sheet.title, "row_start": row_start, "row_end": row_num},
                ))
                chunk_idx += 1
                row_buffer = []
                row_start = row_num + 1
        if row_buffer:
            chunks.append(ExtractedChunk(
                text="\n".join(row_buffer),
                chunk_index=chunk_idx,
                metadata={"sheet": sheet.title, "row_start": row_start, "row_end": row_start + len(row_buffer) - 1},
            ))
            chunk_idx += 1
    wb.close()
    return ExtractionResult(file_path=path, mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            chunks=chunks)
```

### Pattern 8: Prose chunking (512-token recursive split)

**What:** Split any plaintext (or DOCX full text) into chunks with max 512 tokens and 50-token overlap.
**When to use:** TXT, MD, DOCX after full text is assembled.

```python
# Source: langchain-text-splitters 1.1.1 docs
from langchain_text_splitters import RecursiveCharacterTextSplitter

PROSE_CHUNK_TOKENS = 512
PROSE_CHUNK_OVERLAP = 50

def chunk_prose(text: str, chunk_index_offset: int = 0) -> list[ExtractedChunk]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=PROSE_CHUNK_TOKENS,
        chunk_overlap=PROSE_CHUNK_OVERLAP,
        length_function=_token_len,  # use tiktoken cl100k_base
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    parts = splitter.split_text(text)
    return [
        ExtractedChunk(text=p, chunk_index=chunk_index_offset + i, metadata={})
        for i, p in enumerate(parts)
    ]
```

### Pattern 9: Code chunking by function

**What:** Split code files by language using `RecursiveCharacterTextSplitter.from_language()`.
**When to use:** Files with code extensions (.py, .js, .ts, .go, .rs, .java, .c, .cpp, .cs, etc.).

```python
# Source: langchain-text-splitters 1.1.1 — from_language() classmethod
from langchain_text_splitters import RecursiveCharacterTextSplitter, Language

LANGUAGE_MAP: dict[str, Language] = {
    ".py": Language.PYTHON,
    ".js": Language.JS,
    ".ts": Language.TS,
    ".java": Language.JAVA,
    ".go": Language.GO,
    ".rs": Language.RUST,
    ".c": Language.C,
    ".cpp": Language.CPP,
    ".cs": Language.CSHARP,
}

def chunk_code(text: str, suffix: str, chunk_index_offset: int = 0) -> list[ExtractedChunk]:
    lang = LANGUAGE_MAP.get(suffix, Language.PYTHON)
    splitter = RecursiveCharacterTextSplitter.from_language(
        language=lang,
        chunk_size=512,
        chunk_overlap=50,
    )
    parts = splitter.split_text(text)
    return [
        ExtractedChunk(text=p, chunk_index=chunk_index_offset + i, metadata={"language": lang.value})
        for i, p in enumerate(parts)
    ]
```

**Note:** `from_language()` uses language-specific separators (function/class boundaries) but does NOT use AST parsing. It is heuristic (regex-based separators). Full AST chunking (e.g., `astchunk`) would be more precise but adds significant complexity. For this phase, `from_language()` is the correct tradeoff — the requirement says "code by function" but does not require AST-level precision.

### Anti-Patterns to Avoid

- **Unclosed PyMuPDF documents:** Always use `with pymupdf.open(path) as doc:` — unclosed docs cause monotonic memory growth. This is a recorded project decision in STATE.md.
- **Loading full XLSX workbook:** Never use `openpyxl.load_workbook(path)` without `read_only=True` for large files — it loads the entire XML into memory.
- **Importing surya at module load time:** Surya loads PyTorch and model weights at import. Import lazily inside OCRService to avoid slowing app startup.
- **Using default Surya batch size on 12GB VRAM:** Default RECOGNITION_BATCH_SIZE=512 requires ~20GB VRAM. Set to 100 when embedding model is also resident (per STATE.md recorded decision).
- **Returning raw strings from extractors:** Always return `ExtractionResult` — Phase 12 depends on the typed contract including `extracted_images`.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| PDF text extraction | Custom PDF parser | PyMuPDF `page.get_text()` | Handles character encoding, ligatures, right-to-left text, font substitution |
| Embedded image bytes from PDF | Manual xref traversal | `doc.extract_image(xref)` | Handles masks, color spaces, raw vs deflate compressed |
| DOCX XML parsing | zipfile + lxml | python-docx `doc.paragraphs` | DOCX has complex relationships.xml, styles, tracked changes |
| PPTX slide text iteration | zipfile + lxml | python-pptx `slide.shapes` | Handles grouped shapes, notes, headers |
| Recursive token-aware text splitting | Manual sliding window | `RecursiveCharacterTextSplitter` | Token boundary alignment, separator hierarchy, overlap calculation |
| Code splitting by language | Regex function detection | `from_language()` | Language-specific separator lists already tuned |
| OCR on arbitrary images | Raw Tesseract subprocess | pytesseract `image_to_string()` | Handles psm modes, language packs, subprocess management |

**Key insight:** Every "easy" parsing problem in this list has deep edge cases (encoding, compression formats, shapes hierarchy). The libraries encode years of community fixes for exactly these.

---

## Common Pitfalls

### Pitfall 1: Unclosed PyMuPDF document handles
**What goes wrong:** Memory grows unboundedly during a large index run.
**Why it happens:** `pymupdf.open()` returns a `Document` object that holds file descriptors and internal C-level memory. If not closed, resources accumulate.
**How to avoid:** Always `with pymupdf.open(path) as doc:` — never assign then forget.
**Warning signs:** RSS memory grows monotonically across files; eventual OOM kill of the process.

### Pitfall 2: Surya OOM on RTX 4070 Ti when embedding model is resident
**What goes wrong:** GPU OOM during OCR after embedding model is already loaded.
**Why it happens:** Default `RECOGNITION_BATCH_SIZE=512` requires ~20GB VRAM; embedding model takes ~3GB.
**How to avoid:** Set `RECOGNITION_BATCH_SIZE=100` and `DETECTOR_BATCH_SIZE=16` via env vars before Surya loads. This is a recorded STATE.md decision.
**Warning signs:** `torch.cuda.OutOfMemoryError` during `RecognitionPredictor()` call.

### Pitfall 3: Quality score threshold sensitivity
**What goes wrong:** OCR is triggered on text-layer PDFs that had sparse content (title pages, blank pages, TOC), bloating processing time.
**Why it happens:** Sparse but valid pages score low on a chars-per-area heuristic.
**How to avoid:** Add a minimum char count guard: if `char_count < 10`, treat as blank (score=0.0) and skip OCR rather than wasting GPU cycles on blank pages. Only trigger OCR if `0 < score < 0.4`.
**Warning signs:** OCR is being called on title pages and section separators.

### Pitfall 4: python-docx missing images from inline shapes
**What goes wrong:** Images in DOCX are not extracted.
**Why it happens:** python-docx `inline_shapes` does not provide a direct save API; images are stored as relationship targets (`.rels` XML).
**How to avoid:** Access images via `doc.part.rels` and filter for image relationships — iterate `doc.element.body.iter()` looking for `w:drawing` elements, then use `doc.part.related_parts[rId].blob`.
**Warning signs:** `extracted_images` list is empty for DOCX files known to contain images.

### Pitfall 5: openpyxl `data_only=False` returning formula strings
**What goes wrong:** XLSX cells with formulas return `=SUM(A1:A10)` instead of computed values.
**Why it happens:** openpyxl default does not evaluate formulas — it returns the formula string.
**How to avoid:** Always pass `data_only=True` to `load_workbook()`. This reads the cached value from the last save. Note: if the file was never saved with calculated values, cells will be `None`.
**Warning signs:** Extracted text contains `=` prefixed strings.

### Pitfall 6: Encoding failures on plaintext files
**What goes wrong:** `UnicodeDecodeError` when reading code or log files.
**Why it happens:** Non-UTF-8 encoded files (ISO-8859-1, Windows-1252, etc.) are common in older codebases.
**How to avoid:** Use `chardet.detect(raw_bytes)` to detect encoding; fall back to `errors='replace'` if chardet is uncertain (confidence < 0.7).
**Warning signs:** `UnicodeDecodeError` in logs during extraction of `.c` or `.java` files.

### Pitfall 7: Surya imported at module level kills app startup
**What goes wrong:** The FastAPI app (or test collection) takes 10–30 seconds to start.
**Why it happens:** Importing `surya.recognition` triggers PyTorch model download and weight loading.
**How to avoid:** Import Surya lazily inside `OCRService._load_surya()` — only when OCR is first needed.
**Warning signs:** Application startup time increases dramatically after adding Surya.

---

## Code Examples

Verified patterns from official sources:

### PyMuPDF: Open PDF and extract text per page
```python
# Source: PyMuPDF 1.27.2 — pymupdf.readthedocs.io/en/latest/tutorial.html
import pymupdf  # import name changed from 'fitz' in newer versions; 'fitz' still works as alias
with pymupdf.open("document.pdf") as doc:
    for page in doc:
        text = page.get_text("text")
```

### PyMuPDF: Extract embedded images from a page
```python
# Source: PyMuPDF 1.27.2 — pymupdf.readthedocs.io/en/latest/recipes-images.html
with pymupdf.open("document.pdf") as doc:
    for page in doc:
        for img_info in page.get_images(full=True):
            xref = img_info[0]
            img_dict = doc.extract_image(xref)
            # img_dict["image"] → bytes; img_dict["ext"] → "jpeg"/"png"/etc.
```

### Surya OCR on a PIL image
```python
# Source: surya-ocr 0.17.1 — pypi.org/project/surya-ocr/
from PIL import Image
from surya.recognition import RecognitionPredictor
from surya.detection import DetectionPredictor

recognition_predictor = RecognitionPredictor()
detection_predictor = DetectionPredictor()
image = Image.open("scan.png")
results = recognition_predictor([image], det_predictor=detection_predictor)
text = " ".join(line.text for result in results for line in result.text_lines)
```

### pytesseract OCR fallback
```python
# Source: pytesseract 0.3.x official docs
import pytesseract
from PIL import Image

image = Image.open("scan.png")
text = pytesseract.image_to_string(image)
```

### python-pptx: Iterate slides and shapes
```python
# Source: python-pptx 1.0.0 — python-pptx.readthedocs.io/en/latest/user/quickstart.html
from pptx import Presentation
prs = Presentation("presentation.pptx")
for slide in prs.slides:
    for shape in slide.shapes:
        if shape.has_text_frame:
            text = "\n".join(para.text for para in shape.text_frame.paragraphs)
```

### langchain RecursiveCharacterTextSplitter prose
```python
# Source: langchain-text-splitters 1.1.1 docs
from langchain_text_splitters import RecursiveCharacterTextSplitter
splitter = RecursiveCharacterTextSplitter(
    chunk_size=512,
    chunk_overlap=50,
    separators=["\n\n", "\n", ". ", " ", ""],
)
chunks = splitter.split_text(long_text)
```

### langchain from_language code splitting
```python
# Source: langchain-text-splitters 1.1.1 docs
from langchain_text_splitters import RecursiveCharacterTextSplitter, Language
splitter = RecursiveCharacterTextSplitter.from_language(
    language=Language.PYTHON,
    chunk_size=512,
    chunk_overlap=50,
)
chunks = splitter.split_text(python_source)
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `import fitz` | `import pymupdf` | PyMuPDF 1.24+ (2024) | `fitz` still works as alias — no breaking change, but new code should use `pymupdf` |
| Tesseract as primary OCR | Surya primary + Tesseract fallback | 2024–2025 | 10–20x GPU speedup; better multilingual accuracy |
| Full-file text in DB | Content re-read from disk at query time | REQUIREMENTS.md INDX-02 | No stale copies; extraction result is NOT stored — only chunk metadata and vector IDs |
| Fixed-size character splitting | Token-aware recursive splitting | 2023–2024 | Chunks respect sentence/paragraph boundaries; consistent embedding window |

**Deprecated/outdated:**
- `pdfminer.six`: Still functional but slower and lacks image extraction — superseded by PyMuPDF for this use case.
- `PyPDF2/pypdf`: PyPDF2 is archived; pypdf is its continuation but weaker than PyMuPDF for layout fidelity and image access.
- Surya v0.5.x API (`run_recognition`): Changed in 0.6+ to `RecognitionPredictor` class-based API. Do not use old tutorials showing `from surya.model.recognition.model import load_model`.

---

## Open Questions

1. **DOCX image extraction path**
   - What we know: python-docx does not have a clean public `save_image()` API; images are stored as relationship parts.
   - What's unclear: Whether iterating `doc.part.rels` is reliable across all DOCX generators (LibreOffice vs Word vs Google Docs export).
   - Recommendation: Implement via `doc.part.rels` and test with DOCX files from multiple sources. If unreliable, use `zipfile` to read `word/media/` directly — DOCX is a ZIP file.

2. **Quality score threshold calibration**
   - What we know: 0.4 threshold is specified in REQUIREMENTS.md. The heuristic is chars-per-area-normalized.
   - What's unclear: Whether sparse legitimate pages (title pages, sparsely formatted tables) are incorrectly routed to OCR.
   - Recommendation: Add a minimum char count guard (if `len(text.strip()) >= 10` and `score < 0.4`, trigger OCR). The guard prevents wasting OCR cycles on blank pages.

3. **Surya Jetson Xavier compatibility**
   - What we know: STATE.md records that `onnxruntime-gpu` has no ARM64 PyPI wheel; use CPU onnxruntime + buffalo_sc for InsightFace.
   - What's unclear: Whether Surya 0.17.1 specifically works on JetPack PyTorch — Surya depends on PyTorch which needs NVIDIA L4T index on Jetson.
   - Recommendation: OCRService should detect `torch.cuda.is_available()` and gracefully downgrade to pytesseract on ARM64/Jetson. This is not a Phase 11 blocker — Phase 18 validates Jetson.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 9.0.2 |
| Config file | `backend/pyproject.toml` (`[tool.pytest.ini_options]`) |
| Quick run command | `cd backend && python -m pytest tests/extraction/ -x -q` |
| Full suite command | `cd backend && python -m pytest tests/ -q` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| EXTR-01 | PDF text extracted per page; embedded images returned | unit | `pytest tests/extraction/test_pdf.py -x` | ❌ Wave 0 |
| EXTR-01 | quality score computed correctly (0.0 for blank, ~1.0 for dense text page) | unit | `pytest tests/extraction/test_quality.py -x` | ❌ Wave 0 |
| EXTR-02 | DOCX paragraphs extracted; XLSX rows chunked; PPTX one chunk per slide | unit | `pytest tests/extraction/test_office.py -x` | ❌ Wave 0 |
| EXTR-03 | TXT and MD read as UTF-8; encoding fallback on ISO-8859-1 file | unit | `pytest tests/extraction/test_plaintext.py -x` | ❌ Wave 0 |
| EXTR-04 | OCR triggered when quality < 0.4; not triggered when >= 0.4 | unit (mocked OCRService) | `pytest tests/extraction/test_pdf.py::test_ocr_gate -x` | ❌ Wave 0 |
| EXTR-04 | Surya→Tesseract fallback on GPU unavailable | unit (mock surya fail) | `pytest tests/extraction/test_ocr.py::test_fallback -x` | ❌ Wave 0 |
| EXTR-05 | Prose chunks ≤ 512 tokens; code chunks use language separators | unit | `pytest tests/extraction/test_chunking.py -x` | ❌ Wave 0 |
| EXTR-05 | XLSX chunk metadata includes sheet name and row range | unit | `pytest tests/extraction/test_office.py::test_xlsx_metadata -x` | ❌ Wave 0 |

### Sampling Rate

- **Per task commit:** `cd backend && python -m pytest tests/extraction/ -x -q`
- **Per wave merge:** `cd backend && python -m pytest tests/ -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `backend/tests/extraction/__init__.py` — package marker
- [ ] `backend/tests/extraction/conftest.py` — shared fixtures: sample PDF bytes (text-layer), sample PDF bytes (blank/scanned), sample DOCX bytes, sample XLSX bytes, sample PPTX bytes, mock OCRService
- [ ] `backend/tests/extraction/test_pdf.py` — covers EXTR-01, EXTR-04
- [ ] `backend/tests/extraction/test_quality.py` — covers EXTR-01 (quality scoring)
- [ ] `backend/tests/extraction/test_office.py` — covers EXTR-02
- [ ] `backend/tests/extraction/test_plaintext.py` — covers EXTR-03
- [ ] `backend/tests/extraction/test_ocr.py` — covers EXTR-04 (OCRService unit)
- [ ] `backend/tests/extraction/test_chunking.py` — covers EXTR-05
- [ ] Framework install additions: `uv add --dev pymupdf python-docx openpyxl python-pptx surya-ocr pytesseract pillow langchain-text-splitters chardet tiktoken` — none of these are in current `pyproject.toml`

---

## Sources

### Primary (HIGH confidence)

- PyMuPDF 1.27.2 official docs (pymupdf.readthedocs.io) — text extraction methods, embedded image API, OCR integration
- surya-ocr 0.17.1 (pypi.org/project/surya-ocr/) — RecognitionPredictor/DetectionPredictor API, batch size env vars
- python-pptx 1.0.0 official docs (python-pptx.readthedocs.io) — slide/shape/text_frame API
- langchain-text-splitters 1.1.1 (reference.langchain.com/python/langchain_text_splitters/) — RecursiveCharacterTextSplitter, from_language(), Language enum

### Secondary (MEDIUM confidence)

- hypothesis/pdf-text-quality (github.com/hypothesis/pdf-text-quality) — IoU-based quality scoring; confirmed quality threshold concept
- Surya GitHub (github.com/datalab-to/surya) — batch size env vars, VRAM requirements per batch item, CPU/GPU modes
- PyMuPDF discussion #3558 (github.com/pymupdf/PyMuPDF) — community-confirmed OCR decision thresholds in pymupdf4llm internals

### Tertiary (LOW confidence)

- Medium/blog articles on DOCX image extraction via `doc.part.rels` — implementation pattern for DOCX embedded images; needs validation against multiple DOCX generators

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — verified versions via PyPI and official docs
- Architecture: HIGH — based on existing project patterns (provider abstractions, context manager conventions from STATE.md)
- OCR quality gate heuristic: MEDIUM — 0.4 threshold specified in requirements; heuristic implementation is custom but well-grounded
- DOCX image extraction: MEDIUM-LOW — python-docx API limitation confirmed; workaround via rels is community pattern, not officially documented

**Research date:** 2026-03-11
**Valid until:** 2026-04-10 (libraries are stable; Surya API may change — recheck if > 30 days)
