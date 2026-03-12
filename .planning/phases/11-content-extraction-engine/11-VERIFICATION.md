---
phase: 11-content-extraction-engine
verified: 2026-03-12T00:00:00Z
status: passed
score: 22/22 must-haves verified
re_verification: false
---

# Phase 11: Content Extraction Engine Verification Report

**Phase Goal:** Build a content extraction engine that can extract text, metadata, and images from PDF, Office (DOCX/XLSX/PPTX), and plain text/code files, with quality-gated OCR fallback and file-type-aware chunking for downstream embedding.
**Verified:** 2026-03-12
**Status:** passed
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|---------|
| 1 | PDF text extracted per-page with page metadata | VERIFIED | `PDFExtractor.extract()` iterates pages, appends `ExtractedChunk(metadata={"page": page_num+1, ...})` |
| 2 | Embedded PDF images returned as ImageItem with source_page | VERIFIED | `pdf.py` deduplicates by xref and appends `ImageItem(source_page=page_num+1)` |
| 3 | pdf_text_quality() scores 0.0 for blank, near-1.0 for dense, below 0.4 for sparse | VERIFIED | `quality.py` implements char-count/area normalization; 3 tests pass |
| 4 | OCR gate: quality < 0.4 triggers ocr_service.ocr_page(); quality >= 0.4 does not | VERIFIED | `pdf.py` line 45: `if score < 0.4 and ocr_service is not None`; 2 gating tests pass |
| 5 | DOCX paragraphs assembled into prose text | VERIFIED | `office.py` joins non-empty paragraphs with `\n`; test passes |
| 6 | XLSX rows grouped in 100-row chunks with sheet/row_start/row_end metadata | VERIFIED | `XLSX_ROWS_PER_CHUNK=100`; metadata written per chunk; test passes |
| 7 | XLSX formula cells return cached computed values, not formula strings | VERIFIED | `openpyxl.load_workbook(data_only=True)`; test passes |
| 8 | PPTX produces exactly one ExtractedChunk per slide | VERIFIED | `office.py` appends one chunk per slide with `metadata={"slide": slide_num+1}` |
| 9 | PPTX picture shapes extracted as ImageItem objects | VERIFIED | `shape.shape_type == 13` branch collects `ImageItem`; test passes |
| 10 | UTF-8 .txt files read without error; text non-empty | VERIFIED | `plaintext.py` read_bytes + chardet decode; test passes |
| 11 | Non-UTF-8 file detected by chardet and decoded without UnicodeDecodeError | VERIFIED | Confidence threshold 0.7 + errors='replace' fallback; test passes |
| 12 | .md files read with appropriate mime_type | VERIFIED | `MIME_MAP[".md"] = "text/markdown"`; test passes |
| 13 | OCRService with prefer_gpu=True uses Surya predictors | VERIFIED | `ocr.py` lazy `_load_surya()` invoked on first call; test passes with mock |
| 14 | Surya exception falls back to pytesseract | VERIFIED | `except Exception: pass` followed by `pytesseract.image_to_string(image)`; test passes |
| 15 | prefer_gpu=False bypasses Surya entirely | VERIFIED | `if self.prefer_gpu:` guard; `_load_surya` never called in CPU mode; test passes |
| 16 | Surya imported lazily inside _load_surya(), not at module level | VERIFIED | Module-level imports: only `os`, `pytesseract`, `PIL`; Surya imports inside `_load_surya()` |
| 17 | Prose chunks do not exceed 512 tokens | VERIFIED | `RecursiveCharacterTextSplitter(chunk_size=512, length_function=_token_len)`; test verified with tiktoken |
| 18 | Consecutive prose chunks share ~50-token overlap | VERIFIED | `chunk_overlap=50`; test confirms multiple chunks produced |
| 19 | Code chunks use language-specific separators; metadata["language"] set | VERIFIED | `from_language(lang)` + `metadata={"language": lang.value}`; test passes |
| 20 | Unrecognised extensions fall back to Language.PYTHON | VERIFIED | `LANGUAGE_MAP.get(suffix.lower(), Language.PYTHON)` |
| 21 | ExtractorDispatcher routes to correct extractor by extension; unsupported returns error, not exception | VERIFIED | `dispatcher.py` extension set routing; fallback `ExtractionResult(error=...)` |
| 22 | Full public API importable from app.extraction | VERIFIED | `__init__.py` exports `ExtractorDispatcher`, `ExtractionResult`, `ExtractedChunk`, `ImageItem` |

**Score:** 22/22 truths verified

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `backend/app/extraction/base.py` | ExtractionResult, ExtractedChunk, ImageItem dataclasses | VERIFIED | All three dataclasses present and correct |
| `backend/app/extraction/quality.py` | pdf_text_quality() heuristic | VERIFIED | 37-line implementation; char-count/area normalization |
| `backend/app/extraction/pdf.py` | PDFExtractor class | VERIFIED | 81 lines; context manager; quality gate; image dedup |
| `backend/app/extraction/office.py` | OfficeExtractor class (DOCX/XLSX/PPTX) | VERIFIED | 108 lines; three format methods; data_only=True for XLSX |
| `backend/app/extraction/plaintext.py` | PlaintextExtractor class | VERIFIED | 41 lines; chardet with confidence guard; MIME_MAP |
| `backend/app/extraction/ocr.py` | OCRService (Surya + pytesseract) | VERIFIED | 51 lines; lazy Surya; env vars set; fallback path |
| `backend/app/extraction/chunking.py` | ChunkingService, chunk_prose(), chunk_code() | VERIFIED | 72 lines; tiktoken; langchain splitters; LANGUAGE_MAP |
| `backend/app/extraction/dispatcher.py` | ExtractorDispatcher | VERIFIED | 55 lines; routes PDF/Office/text; graceful error return |
| `backend/app/extraction/__init__.py` | Public API exports | VERIFIED | All four symbols exported via __all__ |
| `backend/tests/extraction/conftest.py` | Shared fixtures | VERIFIED | sample_txt_path, sample_iso_path, mock_ocr_service |
| `backend/tests/extraction/test_pdf.py` | 4 passing tests EXTR-01/04 | VERIFIED | 4 tests, 0 skips |
| `backend/tests/extraction/test_quality.py` | 3 passing tests quality heuristic | VERIFIED | 3 tests, 0 skips |
| `backend/tests/extraction/test_office.py` | 5 passing tests EXTR-02 | VERIFIED | 5 tests, 0 skips |
| `backend/tests/extraction/test_plaintext.py` | 3 passing tests EXTR-03 | VERIFIED | 3 tests, 0 skips |
| `backend/tests/extraction/test_ocr.py` | 3 passing tests EXTR-04 OCRService | VERIFIED | 3 tests, 0 skips |
| `backend/tests/extraction/test_chunking.py` | 4 passing tests EXTR-05 | VERIFIED | 4 tests, 0 skips |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `pdf.py` | `quality.py` | `from app.extraction.quality import pdf_text_quality` | WIRED | Import present; called on every page |
| `pdf.py` | `OCRService.ocr_page()` | `ocr_service.ocr_page(page)` | WIRED | Called inside quality < 0.4 branch; tested with mock |
| `office.py` | `base.py` | `from app.extraction.base import ExtractionResult, ExtractedChunk, ImageItem` | WIRED | All three types used in implementation |
| `plaintext.py` | `base.py` | `from app.extraction.base import ExtractionResult, ExtractedChunk` | WIRED | Both types used |
| `ocr.py` | `surya.recognition.RecognitionPredictor` | lazy import inside `_load_surya()` | WIRED | Import deferred correctly; env vars set at module level |
| `ocr.py` | `pytesseract.image_to_string` | fallback branch | WIRED | Called when `prefer_gpu=False` or Surya raises |
| `chunking.py` | `RecursiveCharacterTextSplitter` | prose and code splitters | WIRED | Used in both `chunk_prose()` and `chunk_code()` |
| `chunking.py` | `tiktoken` | `_token_len` helper | WIRED | `tiktoken.get_encoding("cl100k_base")` at module level |
| `dispatcher.py` | `pdf.py` | `PDFExtractor` in EXTENSION_MAP routing | WIRED | `.pdf` suffix → `self._pdf.extract(path, ocr_service=self._ocr)` |
| `dispatcher.py` | `office.py` | `OfficeExtractor` in EXTENSION_MAP routing | WIRED | `.docx/.xlsx/.pptx` → `self._office.extract(path)` |
| `dispatcher.py` | `plaintext.py` | `PlaintextExtractor` in EXTENSION_MAP routing | WIRED | All text extensions → `self._plaintext.extract(path)` |
| `__init__.py` | `dispatcher.py` | `from app.extraction.dispatcher import ExtractorDispatcher` | WIRED | Re-exported in `__all__` |

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|---------|
| EXTR-01 | 11-02 | System can extract text from PDF files (including embedded images extracted separately) | SATISFIED | `PDFExtractor` extracts text per page + `ImageItem` list; 4 tests pass |
| EXTR-02 | 11-03 | System can extract text from DOCX, XLSX, and PPTX files | SATISFIED | `OfficeExtractor` handles all three formats; 5 tests pass |
| EXTR-03 | 11-04 | System can extract text from plain text, Markdown, and code files | SATISFIED | `PlaintextExtractor` with chardet; 3 tests pass |
| EXTR-04 | 11-02, 11-05 | System can OCR images and scanned PDFs; triggers OCR for text-layer PDFs with quality score below 0.4 | SATISFIED | `pdf_text_quality()` + `OCRService` (Surya/pytesseract); quality gate tested |
| EXTR-05 | 11-06, 11-07 | System applies file-type-aware chunking | SATISFIED | `ChunkingService` routes prose→512-token split, code→language-aware split; `ExtractorDispatcher` wires all together |

All 5 requirements SATISFIED. No orphaned requirements — REQUIREMENTS.md traceability table maps exactly EXTR-01 through EXTR-05 to Phase 11.

---

### Anti-Patterns Found

None. Scan results:
- No TODO/FIXME/HACK/PLACEHOLDER comments in `backend/app/extraction/`
- No `return null`/`return {}`/`return []` stub patterns
- No `pytest.mark.skip` remaining in any test file — all Wave 0 stubs replaced

---

### Human Verification Required

None. All behaviors verifiable programmatically:
- Test suite: 22/22 extraction tests pass, 0 skips
- Full suite: 95/95 backend tests pass, 0 failures
- Imports verified programmatically via test execution

The one behavior requiring runtime hardware (Surya GPU) is correctly mocked in tests and guarded by the pytesseract fallback in production.

---

### Summary

Phase 11 goal is fully achieved. Every extractor is implemented, substantive, and wired:

- **EXTR-01 (PDF):** `PDFExtractor` extracts text per page with page metadata and separates embedded images as `ImageItem` objects.
- **EXTR-02 (Office):** `OfficeExtractor` handles DOCX (paragraph assembly), XLSX (100-row chunks, data_only=True), and PPTX (one chunk per slide, image extraction).
- **EXTR-03 (Plaintext/Code):** `PlaintextExtractor` handles UTF-8 and non-UTF-8 files via chardet with a 0.7 confidence guard.
- **EXTR-04 (OCR):** `OCRService` implements Surya GPU primary with pytesseract fallback; quality gate in `PDFExtractor` triggers OCR only when score < 0.4.
- **EXTR-05 (Chunking):** `ChunkingService` routes prose to a 512-token recursive split (tiktoken cl100k_base) and code to language-aware splitters via `from_language()`.
- **Integration:** `ExtractorDispatcher` provides a single `extract(path)` entry point for Phase 12; unsupported extensions return a graceful error result rather than raising.

All 10 required dependencies are present in `pyproject.toml`. The full backend test suite (95 tests) remains green with no regressions.

---

_Verified: 2026-03-12_
_Verifier: Claude (gsd-verifier)_
