---
phase: 14
slug: image-video-pipeline
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-12
---

# Phase 14 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (existing, configured in backend/pyproject.toml) |
| **Config file** | backend/pyproject.toml `[tool.pytest.ini_options]` |
| **Quick run command** | `cd backend && python -m pytest tests/indexer/test_clip_pipeline.py tests/query/test_image_service.py -x -q` |
| **Full suite command** | `cd backend && python -m pytest tests/ -q` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `cd backend && python -m pytest tests/indexer/test_clip_pipeline.py tests/query/test_image_service.py -x -q`
- **After every plan wave:** Run `cd backend && python -m pytest tests/ -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 14-01-01 | 01 | 0 | EXTR-06 | unit | `cd backend && python -m pytest tests/indexer/test_clip_pipeline.py -x -q` | ❌ W0 | ⬜ pending |
| 14-01-02 | 01 | 0 | EXTR-07 | unit | `cd backend && python -m pytest tests/indexer/test_video.py -x -q` | ❌ W0 | ⬜ pending |
| 14-01-03 | 01 | 0 | QURY-05 | unit | `cd backend && python -m pytest tests/query/test_image_service.py -x -q` | ❌ W0 | ⬜ pending |
| 14-01-04 | 01 | 0 | QURY-05,QURY-06 | integration | `cd backend && python -m pytest tests/query/test_image_router.py -x -q` | ❌ W0 | ⬜ pending |
| 14-02-01 | 02 | 1 | EXTR-06 | unit | `cd backend && python -m pytest tests/indexer/test_clip_pipeline.py::test_upsert_image -x` | ❌ W0 | ⬜ pending |
| 14-02-02 | 02 | 1 | EXTR-06 | unit | `cd backend && python -m pytest tests/indexer/test_clip_pipeline.py::test_upsert_extracted_image -x` | ❌ W0 | ⬜ pending |
| 14-02-03 | 02 | 1 | EXTR-07 | unit | `cd backend && python -m pytest tests/indexer/test_video.py::test_keyframe_count_short_clip -x` | ❌ W0 | ⬜ pending |
| 14-02-04 | 02 | 1 | EXTR-07 | unit | `cd backend && python -m pytest tests/indexer/test_video.py::test_keyframe_skip_long_video -x` | ❌ W0 | ⬜ pending |
| 14-02-05 | 02 | 1 | EXTR-07 | unit | `cd backend && python -m pytest tests/indexer/test_clip_pipeline.py::test_upsert_video_keyframes -x` | ❌ W0 | ⬜ pending |
| 14-03-01 | 03 | 1 | EXTR-06 | unit | `cd backend && python -m pytest tests/indexer/test_service.py::test_image_file_triggers_clip -x` | ❌ W0 | ⬜ pending |
| 14-04-01 | 04 | 2 | QURY-05 | unit | `cd backend && python -m pytest tests/query/test_image_service.py::test_search_by_text -x` | ❌ W0 | ⬜ pending |
| 14-04-02 | 04 | 2 | QURY-05 | integration | `cd backend && python -m pytest tests/query/test_image_router.py::test_image_search_endpoint -x` | ❌ W0 | ⬜ pending |
| 14-04-03 | 04 | 2 | QURY-06 | integration | `cd backend && python -m pytest tests/query/test_image_router.py::test_image_similar_endpoint -x` | ❌ W0 | ⬜ pending |
| 14-05-01 | 05 | 3 | QURY-05 | manual | See Manual-Only Verifications | N/A | ⬜ pending |
| 14-05-02 | 05 | 3 | QURY-06 | manual | See Manual-Only Verifications | N/A | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/tests/indexer/test_clip_pipeline.py` — stubs for EXTR-06: CLIPPipeline.upsert_image, upsert_extracted_image, upsert_video_keyframes
- [ ] `backend/tests/indexer/test_video.py` — stubs for EXTR-07: keyframe count, skip long video
- [ ] `backend/tests/indexer/test_service.py` — add stub for test_image_file_triggers_clip (EXTR-06 indexer routing)
- [ ] `backend/tests/query/test_image_service.py` — stubs for QURY-05: ImageQueryService.search_by_text
- [ ] `backend/tests/query/test_image_router.py` — stubs for QURY-05 + QURY-06 endpoints
- [ ] Framework install: not needed — pytest already installed

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Search "sunset over mountains" returns matching photos | QURY-05 | Visual relevance is subjective; automated test only checks API returns results | 1. Index a folder of photos. 2. Search "sunset over mountains". 3. Verify top results are visually relevant. |
| Upload a photo and get visually similar results | QURY-06 | Visual similarity judgment requires human evaluation | 1. Open image search page. 2. Upload a landscape photo. 3. Verify returned images are visually similar. |
| Image thumbnails display correctly in search results | QURY-05, QURY-06 | Browser rendering requires visual inspection | 1. Perform image search. 2. Verify images render (not broken icons). 3. Check `/api/image/serve` response. |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
