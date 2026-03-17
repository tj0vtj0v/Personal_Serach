---
phase: 16
slug: ssh-source-connector
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-17
---

# Phase 16 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x |
| **Config file** | backend/pyproject.toml or pytest.ini |
| **Quick run command** | `cd backend && python -m pytest tests/test_ssh_source_connector.py -x -q` |
| **Full suite command** | `cd backend && python -m pytest tests/ -x -q` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `cd backend && python -m pytest tests/test_ssh_source_connector.py -x -q`
- **After every plan wave:** Run `cd backend && python -m pytest tests/ -x -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 16-01-01 | 01 | 1 | SRCS-02 | unit | `cd backend && python -m pytest tests/test_ssh_source_connector.py::test_ssh_connector_discover -x -q` | ❌ W0 | ⬜ pending |
| 16-01-02 | 01 | 1 | SRCS-02 | unit | `cd backend && python -m pytest tests/test_ssh_source_connector.py::test_ssh_connector_canonical_path -x -q` | ❌ W0 | ⬜ pending |
| 16-01-03 | 01 | 1 | SRCS-02 | unit | `cd backend && python -m pytest tests/test_ssh_source_connector.py::test_ssh_credentials_loading -x -q` | ❌ W0 | ⬜ pending |
| 16-02-01 | 02 | 1 | SRCS-02 | unit | `cd backend && python -m pytest tests/test_indexer_service.py::test_deletion_detection -x -q` | ❌ W0 | ⬜ pending |
| 16-02-02 | 02 | 1 | SRCS-02 | unit | `cd backend && python -m pytest tests/test_indexer_service.py::test_ssh_source_dispatch -x -q` | ❌ W0 | ⬜ pending |
| 16-03-01 | 03 | 2 | SRCS-02 | unit | `cd backend && python -m pytest tests/test_source_router.py::test_register_ssh_source -x -q` | ❌ W0 | ⬜ pending |
| 16-03-02 | 03 | 2 | SRCS-02 | unit | `cd backend && python -m pytest tests/test_source_router.py::test_store_ssh_credentials -x -q` | ❌ W0 | ⬜ pending |
| 16-04-01 | 04 | 2 | SRCS-02 | integration | `cd backend && python -m pytest tests/test_ssh_integration.py -x -q` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_ssh_source_connector.py` — stubs for SSHSourceConnector (discover, canonical path, credentials)
- [ ] `tests/test_indexer_service.py` — stubs for deletion detection and source dispatch
- [ ] `tests/test_source_router.py` — stubs for SSH source registration and credential storage
- [ ] `tests/test_ssh_integration.py` — integration stubs for end-to-end SSH indexing
- [ ] `paramiko>=3.5,<5` — install if not present

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| SSH connection to real remote host | SRCS-02 | Requires live SSH server | Register SSH source in UI, trigger index run, verify files appear in search |
| Credential security (no plaintext in DB) | SRCS-02 | DB inspection required | Check Source row — confirm no password/key fields stored |
| Remote file attribution in search results | SRCS-02 | UI check | Search for indexed remote file, verify result shows `hostname:/remote/path` |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
