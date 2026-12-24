"""Small dependency-free helpers shared by repository benchmark runners."""

from __future__ import annotations

import json
import platform
import sys
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np


def deterministic_signal(
    sample_rate: int,
    duration_seconds: float,
    *,
    seed: int = 20261208,
) -> np.ndarray:
    """Build repeatable, musically useful test material without audio assets."""
    frames = max(1, int(round(sample_rate * duration_seconds)))
    time_axis = np.arange(frames, dtype=np.float64) / float(sample_rate)
    envelope = 0.62 + 0.28 * np.sin(2.0 * np.pi * 0.7 * time_axis) ** 2
    pitched = (
        0.34 * np.sin(2.0 * np.pi * 110.0 * time_axis)
        + 0.16 * np.sin(2.0 * np.pi * 223.0 * time_axis)
        + 0.07 * np.sin(2.0 * np.pi * 701.0 * time_axis)
    )
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(frames, dtype=np.float64) * 0.012
    signal = (pitched * envelope + noise).astype(np.float32)
    return np.ascontiguousarray(signal)


def environment_record() -> dict[str, Any]:
    return {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "numpy": np.__version__,
    }


def peak_rss_bytes() -> int | None:
    """Return peak resident memory (RSS/working set) where supported."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCountersEx(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
                ("PrivateUsage", ctypes.c_size_t),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.argtypes = []
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(ProcessMemoryCountersEx),
            wintypes.DWORD,
        ]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        counters = ProcessMemoryCountersEx()
        counters.cb = ctypes.sizeof(counters)
        process = kernel32.GetCurrentProcess()
        if not psapi.GetProcessMemoryInfo(
            process, ctypes.byref(counters), counters.cb
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        return int(counters.PeakWorkingSetSize)

    try:
        import resource
    except ImportError:
        return None
    value = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    # Linux reports KiB; macOS reports bytes.
    return value if sys.platform == "darwin" else value * 1024


def timed(call: Callable[[], Any]) -> tuple[Any, float]:
    started = time.perf_counter()
    result = call()
    return result, time.perf_counter() - started


def resource_budget_violations(
    results: list[dict[str, Any]],
    *,
    peak_rss: int | None,
    max_rss_gb: float | None,
    max_wall_seconds: float | None,
    wall_time_key: str = "roundtrip_wall_seconds",
    wall_time_label: str = "round-trip",
) -> list[str]:
    """Evaluate optional per-item wall-time and process peak-RSS budgets."""
    violations: list[str] = []
    if max_wall_seconds is not None:
        for item in results:
            measured = float(item[wall_time_key])
            if measured > max_wall_seconds:
                violations.append(
                    f"{item['duration_seconds']:g}s {wall_time_label} took "
                    f"{measured:.2f}s (budget {max_wall_seconds:.2f}s)"
                )
    if max_rss_gb is not None:
        if peak_rss is None:
            violations.append(
                "peak RSS measurement is unavailable; cannot evaluate "
                f"{max_rss_gb:.2f} GiB budget"
            )
        else:
            budget_bytes = max_rss_gb * (1024 ** 3)
            if peak_rss > budget_bytes:
                violations.append(
                    f"peak RSS was {peak_rss / (1024 ** 3):.2f} GiB "
                    f"(budget {max_rss_gb:.2f} GiB)"
                )
    return violations



def _audio_matrix(audio: np.ndarray, name: str) -> np.ndarray:
    value = np.asarray(audio, dtype=np.float32)
    if value.ndim == 1:
        value = value[:, None]
    if value.ndim != 2 or value.shape[1] not in {1, 2}:
        raise ValueError(f"{name} must be mono or stereo audio")
    if not np.isfinite(value).all():
        raise ValueError(f"{name} contains non-finite samples")
    return np.ascontiguousarray(value, dtype=np.float32)


def _audio_rms(audio: np.ndarray) -> float:
    value = np.asarray(audio, dtype=np.float64)
    return float(np.sqrt(np.mean(np.square(value)))) if value.size else 0.0


def match_rms_pair(
    reference: np.ndarray,
    processed: np.ndarray,
    *,
    peak_ceiling: float = 0.98,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """RMS-match two mono/stereo mixes and apply one shared safety gain."""
    if (
        isinstance(peak_ceiling, bool)
        or not np.isfinite(float(peak_ceiling))
        or not 0.1 <= float(peak_ceiling) <= 1.0
    ):
        raise ValueError("peak_ceiling must be finite and between 0.1 and 1.0")
    reference_value = _audio_matrix(reference, "reference")
    processed_value = _audio_matrix(processed, "processed")
    if reference_value.shape[1] != processed_value.shape[1]:
        raise ValueError("reference and processed channel counts must match")

    frame_count = max(len(reference_value), len(processed_value))
    if len(reference_value) < frame_count:
        reference_value = np.pad(
            reference_value, ((0, frame_count - len(reference_value)), (0, 0))
        )
    if len(processed_value) < frame_count:
        processed_value = np.pad(
            processed_value, ((0, frame_count - len(processed_value)), (0, 0))
        )

    reference_rms_before = _audio_rms(reference_value)
    processed_rms_before = _audio_rms(processed_value)
    if reference_rms_before <= 0.0 or processed_rms_before <= 0.0:
        raise ValueError("reference and processed audio must both have non-zero RMS")

    match_gain = reference_rms_before / processed_rms_before
    matched_processed = np.asarray(
        processed_value * np.float32(match_gain), dtype=np.float32
    )
    reference_peak_before = (
        float(np.max(np.abs(reference_value))) if reference_value.size else 0.0
    )
    processed_peak_after_match = (
        float(np.max(np.abs(matched_processed))) if matched_processed.size else 0.0
    )
    common_peak = max(reference_peak_before, processed_peak_after_match)
    common_safety_gain = (
        min(1.0, float(peak_ceiling) / common_peak)
        if common_peak > 0.0 else 1.0
    )
    reference_out = np.ascontiguousarray(
        reference_value * np.float32(common_safety_gain), dtype=np.float32
    )
    processed_out = np.ascontiguousarray(
        matched_processed * np.float32(common_safety_gain), dtype=np.float32
    )
    reference_rms_after = _audio_rms(reference_out)
    processed_rms_after = _audio_rms(processed_out)
    rms_delta_db = 20.0 * np.log10(
        max(processed_rms_after, 1e-12) / max(reference_rms_after, 1e-12)
    )
    reference_peak_after = (
        float(np.max(np.abs(reference_out))) if reference_out.size else 0.0
    )
    processed_peak_after = (
        float(np.max(np.abs(processed_out))) if processed_out.size else 0.0
    )
    if max(reference_peak_after, processed_peak_after) > float(peak_ceiling) + 1e-6:
        raise RuntimeError("RMS-matched pair exceeded its shared peak ceiling")

    report = {
        "frame_count": int(frame_count),
        "reference_rms_before": reference_rms_before,
        "processed_rms_before": processed_rms_before,
        "processed_match_gain_linear": float(match_gain),
        "processed_match_gain_db": float(20.0 * np.log10(match_gain)),
        "common_safety_gain_linear": float(common_safety_gain),
        "common_safety_gain_db": (
            float(20.0 * np.log10(common_safety_gain))
            if common_safety_gain > 0.0 else None
        ),
        "reference_rms_after": reference_rms_after,
        "processed_rms_after": processed_rms_after,
        "rms_delta_db_after": float(rms_delta_db),
        "reference_peak_after": reference_peak_after,
        "processed_peak_after": processed_peak_after,
        "peak_ceiling": float(peak_ceiling),
        "common_gain_applied_to_both": True,
    }
    return reference_out, processed_out, report


def write_report(path: str | Path, payload: dict[str, Any]) -> Path:
    destination = Path(path).expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False,
                   allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return destination
