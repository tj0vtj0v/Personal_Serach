"""
RED-phase tests for backend/app/hardware.py.

All tests MUST fail with ImportError until hardware.py is implemented (Plan 05-02).
This file defines the exact public API contract that hardware.py must satisfy.

Requirements: INFRA-05, DEPLOY-02
"""
import pynvml
import pytest

from app.hardware import (
    HardwareProfile,
    HardwareTier,
    apply_hardware_defaults,
    detect_hardware_profile,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_mock_pynvml_large(monkeypatch):
    """Patch pynvml to simulate a GPU with 12.0 GB VRAM."""
    vram_bytes = int(12.0 * 1024**3)

    class FakeMemInfo:
        total = vram_bytes

    monkeypatch.setattr("pynvml.nvmlInit", lambda: None)
    monkeypatch.setattr("pynvml.nvmlDeviceGetCount", lambda: 1)
    monkeypatch.setattr("pynvml.nvmlDeviceGetHandleByIndex", lambda idx: object())
    monkeypatch.setattr("pynvml.nvmlDeviceGetMemoryInfo", lambda handle: FakeMemInfo())
    monkeypatch.setattr("pynvml.nvmlDeviceGetName", lambda handle: "NVIDIA GeForce RTX 4090")
    monkeypatch.setattr("pynvml.nvmlShutdown", lambda: None)


def _make_mock_pynvml_medium(monkeypatch):
    """Patch pynvml to simulate a GPU with 6.0 GB VRAM."""
    vram_bytes = int(6.0 * 1024**3)

    class FakeMemInfo:
        total = vram_bytes

    monkeypatch.setattr("pynvml.nvmlInit", lambda: None)
    monkeypatch.setattr("pynvml.nvmlDeviceGetCount", lambda: 1)
    monkeypatch.setattr("pynvml.nvmlDeviceGetHandleByIndex", lambda idx: object())
    monkeypatch.setattr("pynvml.nvmlDeviceGetMemoryInfo", lambda handle: FakeMemInfo())
    monkeypatch.setattr("pynvml.nvmlDeviceGetName", lambda handle: "NVIDIA GeForce RTX 3060")
    monkeypatch.setattr("pynvml.nvmlShutdown", lambda: None)


# ---------------------------------------------------------------------------
# INFRA-05 Tests
# ---------------------------------------------------------------------------


def test_large_tier(monkeypatch):
    """VRAM >= 10 GB -> LARGE tier, vram_gb=12.0, no detection_warning."""
    monkeypatch.delenv("HARDWARE_PROFILE", raising=False)
    _make_mock_pynvml_large(monkeypatch)
    monkeypatch.setattr("psutil.cpu_count", lambda logical=True: 8 if logical is False else 16)

    profile = detect_hardware_profile()

    assert isinstance(profile, HardwareProfile)
    assert profile.tier == HardwareTier.LARGE
    assert profile.vram_gb == pytest.approx(12.0, rel=0.01)
    assert profile.detection_warning is None


def test_medium_tier(monkeypatch):
    """VRAM 4-10 GB -> MEDIUM tier."""
    monkeypatch.delenv("HARDWARE_PROFILE", raising=False)
    _make_mock_pynvml_medium(monkeypatch)
    monkeypatch.setattr("psutil.cpu_count", lambda logical=True: 8 if logical is False else 16)

    profile = detect_hardware_profile()

    assert profile.tier == HardwareTier.MEDIUM


def test_cpu_only_no_gpu(monkeypatch):
    """pynvml.nvmlInit() raises NVMLError -> CPU_ONLY tier, vram_gb=None."""
    monkeypatch.delenv("HARDWARE_PROFILE", raising=False)

    def raise_nvml_error():
        raise pynvml.NVMLError(0)

    monkeypatch.setattr("pynvml.nvmlInit", raise_nvml_error)
    monkeypatch.setattr("psutil.cpu_count", lambda logical=True: 4 if logical is False else 8)

    profile = detect_hardware_profile()

    assert profile.tier == HardwareTier.CPU_ONLY
    assert profile.vram_gb is None


def test_nvml_failure_falls_back(monkeypatch):
    """pynvml.nvmlInit() raises OSError -> CPU_ONLY tier AND detection_warning is not None."""
    monkeypatch.delenv("HARDWARE_PROFILE", raising=False)

    def raise_os_error():
        raise OSError("libnvidia-ml.so.1: cannot open shared object file")

    monkeypatch.setattr("pynvml.nvmlInit", raise_os_error)
    monkeypatch.setattr("psutil.cpu_count", lambda logical=True: 4 if logical is False else 8)

    profile = detect_hardware_profile()

    assert profile.tier == HardwareTier.CPU_ONLY
    assert profile.detection_warning is not None
    assert isinstance(profile.detection_warning, str)


def test_cpu_cores_detected(monkeypatch):
    """psutil.cpu_count(logical=False) == 8 -> profile.cpu_physical_cores == 8."""
    monkeypatch.delenv("HARDWARE_PROFILE", raising=False)

    def raise_os_error():
        raise OSError("no GPU")

    monkeypatch.setattr("pynvml.nvmlInit", raise_os_error)
    monkeypatch.setattr("psutil.cpu_count", lambda logical=True: 8 if logical is False else 16)

    profile = detect_hardware_profile()

    assert profile.cpu_physical_cores == 8


# ---------------------------------------------------------------------------
# DEPLOY-02 Tests
# ---------------------------------------------------------------------------


def test_large_tier_sets_env_defaults(monkeypatch):
    """apply_hardware_defaults(large_profile) sets correct OLLAMA_MODEL and EMBEDDING_MODEL."""
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    monkeypatch.delenv("EMBEDDING_MODEL", raising=False)

    large_profile = HardwareProfile(
        tier=HardwareTier.LARGE,
        vram_gb=12.0,
        cpu_physical_cores=8,
        gpu_name="NVIDIA GeForce RTX 4090",
        detection_warning=None,
    )

    apply_hardware_defaults(large_profile)

    import os
    assert os.environ["OLLAMA_MODEL"] == "llama3.1:8b"
    assert os.environ["EMBEDDING_MODEL"] == "nomic-ai/nomic-embed-text-v1.5"


def test_hardware_profile_env_override(monkeypatch):
    """HARDWARE_PROFILE=medium overrides detected large VRAM -> tier=MEDIUM."""
    monkeypatch.setenv("HARDWARE_PROFILE", "medium")
    _make_mock_pynvml_large(monkeypatch)  # 12 GB would normally be LARGE
    monkeypatch.setattr("psutil.cpu_count", lambda logical=True: 8 if logical is False else 16)

    profile = detect_hardware_profile()

    assert profile.tier == HardwareTier.MEDIUM


def test_direct_model_override_not_clobbered(monkeypatch):
    """Pre-set OLLAMA_MODEL=mistral; apply_hardware_defaults must NOT overwrite it."""
    monkeypatch.setenv("OLLAMA_MODEL", "mistral")
    monkeypatch.delenv("EMBEDDING_MODEL", raising=False)

    large_profile = HardwareProfile(
        tier=HardwareTier.LARGE,
        vram_gb=12.0,
        cpu_physical_cores=8,
        gpu_name="NVIDIA GeForce RTX 4090",
        detection_warning=None,
    )

    apply_hardware_defaults(large_profile)

    import os
    assert os.environ["OLLAMA_MODEL"] == "mistral"
