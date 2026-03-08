"""
Hardware detection module for PersonalSearch backend.

Detects GPU VRAM via pynvml and selects the appropriate hardware tier,
then injects model defaults into os.environ using setdefault() so that
user-provided values in .env are never overwritten.

Requirements: INFRA-05, DEPLOY-02
"""
import logging
import os
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Public types
# ---------------------------------------------------------------------------


class HardwareTier(str, Enum):
    LARGE = "large"      # >= 10 GB VRAM
    MEDIUM = "medium"    # 4–10 GB VRAM
    CPU_ONLY = "cpu_only"  # < 4 GB VRAM or no GPU


@dataclass(frozen=True)
class HardwareProfile:
    tier: HardwareTier
    vram_gb: float | None
    cpu_physical_cores: int | None
    gpu_name: str | None
    detection_warning: str | None


# ---------------------------------------------------------------------------
# Tier-to-model defaults (LOCKED from CONTEXT.md + RESEARCH.md)
# ---------------------------------------------------------------------------

TIER_DEFAULTS: dict[HardwareTier, dict[str, str]] = {
    HardwareTier.LARGE: {
        "OLLAMA_MODEL": "llama3.1:8b",
        "EMBEDDING_MODEL": "nomic-ai/nomic-embed-text-v1.5",
    },
    HardwareTier.MEDIUM: {
        "OLLAMA_MODEL": "llama3.2:3b",
        "EMBEDDING_MODEL": "all-MiniLM-L6-v2",
    },
    HardwareTier.CPU_ONLY: {
        "OLLAMA_MODEL": "llama3.2:1b",
        "EMBEDDING_MODEL": "all-MiniLM-L6-v2",
    },
}


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------


def _detect_gpu() -> tuple[float | None, str | None, str | None]:
    """
    Attempt to detect GPU VRAM via pynvml.

    Returns:
        (vram_gb, gpu_name, warning_msg)
        - vram_gb is None when no GPU is usable.
        - warning_msg is None on success, non-None on any failure.
    """
    try:
        import pynvml

        pynvml.nvmlInit()
        try:
            count = pynvml.nvmlDeviceGetCount()
            if count == 0:
                return (None, None, "No NVIDIA GPU devices found")

            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
            vram_gb = mem.total / (1024 ** 3)

            name = pynvml.nvmlDeviceGetName(handle)
            if isinstance(name, bytes):
                name = name.decode()

            return (vram_gb, name, None)
        finally:
            pynvml.nvmlShutdown()

    except pynvml.NVMLError as exc:
        return (None, None, f"NVMLError: {exc}")
    except ImportError as exc:
        return (None, None, f"pynvml not available: {exc}")
    except OSError as exc:
        return (None, None, f"OSError during GPU detection: {exc}")
    except Exception as exc:  # noqa: BLE001
        return (None, None, f"Unexpected GPU detection error: {exc}")


def _detect_cpu_cores() -> int | None:
    """Return the number of physical CPU cores, or None if psutil unavailable."""
    try:
        import psutil
        return psutil.cpu_count(logical=False)
    except Exception:  # noqa: BLE001
        return None


def _vram_to_tier(vram_gb: float) -> HardwareTier:
    """Map a VRAM amount in GB to the appropriate HardwareTier."""
    if vram_gb >= 10.0:
        return HardwareTier.LARGE
    if vram_gb >= 4.0:
        return HardwareTier.MEDIUM
    return HardwareTier.CPU_ONLY


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def detect_hardware_profile() -> HardwareProfile:
    """
    Detect hardware capabilities and return a HardwareProfile.

    HARDWARE_PROFILE env var overrides auto-detection entirely (checked first).
    On any GPU detection failure, falls back to CPU_ONLY and logs a WARNING.
    """
    cpu_physical_cores = _detect_cpu_cores()

    # --- Override path ---
    override = os.getenv("HARDWARE_PROFILE")
    if override is not None:
        tier = HardwareTier(override.lower())
        return HardwareProfile(
            tier=tier,
            vram_gb=None,
            cpu_physical_cores=cpu_physical_cores,
            gpu_name=None,
            detection_warning=None,
        )

    # --- Auto-detection path ---
    vram_gb, gpu_name, warning = _detect_gpu()

    if warning is not None:
        logger.warning(
            "Hardware detection warning: %s — falling back to cpu-only tier", warning
        )
        tier = HardwareTier.CPU_ONLY
    elif vram_gb is None:
        tier = HardwareTier.CPU_ONLY
    else:
        tier = _vram_to_tier(vram_gb)

    return HardwareProfile(
        tier=tier,
        vram_gb=vram_gb,
        cpu_physical_cores=cpu_physical_cores,
        gpu_name=gpu_name,
        detection_warning=warning,
    )


def apply_hardware_defaults(profile: HardwareProfile) -> None:
    """
    Inject tier-appropriate model defaults into os.environ.

    Uses os.environ.setdefault() so that values already present
    (e.g. from a user .env file) are never overwritten.
    """
    for key, value in TIER_DEFAULTS[profile.tier].items():
        os.environ.setdefault(key, value)
