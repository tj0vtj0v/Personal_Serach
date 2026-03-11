---
phase: 11
slug: content-extraction-engine
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-11
---

# Phase 11 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.0.2 |
| **Config file** | `backend/pyproject.toml` (`[tool.pytest.ini_options]`) |
| **Quick run command** | `cd backend && python -m pytest tests/extraction/ -x -q` |
| **Full suite command** | `cd backend && python -m pytest tests/ -q` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `cd backend && python -m pytest tests/extraction/ -x -q`
- **After every plan wave:** Run `cd backend && python -m pytest tests/ -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 11-01-01 | 01 | 0 | EXTR-01, EXTR-02, EXTR-03, EXTR-04, EXTR-05 | unit (stubs) | `cd backend && python -m pytest tests/extraction/ -x -q` | ❌ W0 | ⬜ pending |
| 11-02-01 | 02 | 1 | EXTR-01 | unit | `cd backend && python -m pytest tests/extraction/test_pdf.py tests/extraction/test_quality.py -x -q` | ❌ W0 | ⬜ pending |
| 11-03-01 | 03 | 1 | EXTR-02 | unit | `cd backend && python -m pytest tests/extraction/test_office.py -x -q` | ❌ W0 | ⬜ pending |
| 11-04-01 | 04 | 1 | EXTR-03 | unit | `cd backend && python -m pytest tests/extraction/test_plaintext.py -x -q` | ❌ W0 | ⬜ pending |
| 11-05-01 | 05 | 2 | EXTR-04 | unit | `cd backend && python -m pytest tests/extraction/test_ocr.py -x -q` | ❌ W0 | ⬜ pending |
| 11-06-01 | 06 | 2 | EXTR-05 | unit | `cd backend && python -m pytest tests/extraction/test_chunking.py -x -q` | ❌ W0 | ⬜ pending |
| 11-07-01 | 07 | 3 | EXTR-01–05 | integration | `cd backend && python -m pytest tests/extraction/ -x -q` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/tests/extraction/__init__.py` — package marker
- [ ] `backend/tests/extraction/conftest.py` — shared fixtures: sample PDF bytes (text-layer), sample PDF bytes (blank/scanned), sample DOCX bytes, sample XLSX bytes, sample PPTX bytes, mock OCRService
- [ ] `backend/tests/extraction/test_pdf.py` — stubs for EXTR-01, EXTR-04
- [ ] `backend/tests/extraction/test_quality.py` — stubs for EXTR-01 (quality scoring)
- [ ] `backend/tests/extraction/test_office.py` — stubs for EXTR-02
- [ ] `backend/tests/extraction/test_plaintext.py` — stubs for EXTR-03
- [ ] `backend/tests/extraction/test_ocr.py` — stubs for EXTR-04 (OCRService unit)
- [ ] `backend/tests/extraction/test_chunking.py` — stubs for EXTR-05
- [ ] Dependencies: `uv add pymupdf python-docx openpyxl python-pptx surya-ocr pytesseract pillow langchain-text-splitters chardet tiktoken` + `uv add --dev` counterparts

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Surya GPU-accelerated OCR on real scanned PDF produces legible text | EXTR-04 | Requires real GPU + real scanned document; can't mock meaningfully | Run `ExtractorDispatcher().extract(scanned.pdf)` on a known scanned PDF; verify `ocr_used=True` and text is legible |
| DOCX with embedded images from LibreOffice/Word/Google Docs exports | EXTR-01 | Cross-generator DOCX compatibility not testable with synthetic fixtures | Test against real DOCX files from 3 generators; verify `extracted_images` is non-empty |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
