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


def write_report(path: str | Path, payload: dict[str, Any]) -> Path:
    destination = Path(path).expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False,
                   allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return destination
