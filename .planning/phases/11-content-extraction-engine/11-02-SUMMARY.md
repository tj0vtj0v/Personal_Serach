---
phase: 11-content-extraction-engine
plan: "02"
subsystem: extraction
tags: [pdf, ocr, quality-gate, pymupdf, tdd]
dependency_graph:
  requires: [11-01]
  provides: [PDFExtractor, pdf_text_quality]
  affects: [phase-12-indexer]
tech_stack:
  added: []
  patterns: [tdd-red-green, quality-gate-ocr, context-manager-pymupdf]
key_files:
  created:
    - backend/app/extraction/pdf.py
    - backend/app/extraction/quality.py
  modified:
    - backend/tests/extraction/test_pdf.py
    - backend/tests/extraction/test_quality.py
decisions:
  - "insert_textbox() required for dense text PDF fixtures -- insert_text() clips at page width"
  - "char_count < 10 guard prevents OCR on sparse title pages"
metrics:
  duration_minutes: 7
  completed_date: "2026-03-11"
  tasks_completed: 1
  files_changed: 4
---

# Phase 11 Plan 02: PDF Extractor and Quality Heuristic Summary

**One-liner:** PDFExtractor with quality-gated OCR using PyMuPDF context manager; pdf_text_quality normalizes char density against A4 area (threshold 0.4).

## What Was Built

### backend/app/extraction/quality.py

pdf_text_quality(page, text: str) -> float heuristic:
- Returns 0.0 for empty text or char_count < 10
- Normalizes char_count against expected chars for page area (A4 ~2500 chars)
- Caps at 1.0

### backend/app/extraction/pdf.py

PDFExtractor class with extract(path, ocr_service=None) -> ExtractionResult:
- Always uses context manager: with pymupdf.open(path) as doc
- Per-page: get_text(), compute quality, conditionally call ocr_service.ocr_page(page)
- Per-page: get_images(full=True) with xref deduplication, doc.extract_image(xref) -> ImageItem
- Sets ocr_used=True when any page triggers OCR

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 RED | TDD -- failing PDF + quality tests | 5387194 | test_pdf.py, test_quality.py |
| 1 GREEN | TDD -- implement PDFExtractor + pdf_text_quality | f5e159a | pdf.py |

## Verification Results

7 passed (PDF+quality tests), 88 passed full suite, 7 skipped.

## Deviations from Plan

**[Rule 1 - Bug] insert_text() clips to single line**
- insert_text((50,50), text) gives ~90 chars; insert_textbox(page.rect, text) gives ~2500 chars
- Fix applied in test fixture _create_text_pdf

## Decisions Made

1. insert_textbox() for dense PDF fixtures (not insert_text)
2. char_count < 10 guard prevents wasted OCR on title pages
3. xref deduplication prevents duplicate ImageItem entries

## Self-Check: PASSED

- backend/app/extraction/pdf.py: EXISTS (f5e159a)
- backend/app/extraction/quality.py: EXISTS (5387194)
- All 7 tests pass, full suite 88 passed
