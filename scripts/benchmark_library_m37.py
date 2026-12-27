"""Benchmark available bundled audio, IRO manifest payloads and descriptor search.

Run on Windows with:
    python scripts/benchmark_library_m37.py --output reawarp-m37-library-windows.json

The benchmark creates a disposable SQLite database, indexes every supported audio
file below samples/, reports manifest metadata separately from available/indexed
IRO WAV payloads, then times repeated similarity searches. It never edits source audio.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np

from reawarp.library.store import SampleLibrary
from reawarp.samples.catalog import SAMPLE_ROOT


def _process_memory_metrics() -> dict[str, int] | None:
    """Return current Windows working-set and private-byte counters."""
    if os.name != "nt":
        return None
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
        error = ctypes.get_last_error()
        raise ctypes.WinError(error)
    return {
        "working_set_bytes": int(counters.WorkingSetSize),
        "private_bytes": int(counters.PrivateUsage),
    }


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * fraction))))
    return float(ordered[index])


def _iro_manifest_availability(indexing: dict[str, Any]) -> dict[str, Any]:
    """Describe manifest records separately from their playable audio payloads."""
    missing = list(indexing.get("manifest_missing", []))
    missing_with_hash = list(indexing.get("manifest_missing_with_sha256", []))
    missing_without_hash = list(indexing.get("manifest_missing_without_sha256", []))
    available_unindexed = list(indexing.get("manifest_available_unindexed", []))
    hash_verified = list(indexing.get("manifest_hash_verified", []))
    hash_mismatched = list(indexing.get("manifest_hash_mismatched", []))
    hash_unverified = list(indexing.get("manifest_hash_unverified", []))
    hash_errors = list(indexing.get("manifest_hash_errors", []))
    return {
        "records": int(indexing.get(
            "manifest_records", indexing.get("manifest_assets", 0)
        )),
        "unique_payload_paths": int(indexing.get("manifest_assets", 0)),
        "payloads_available": int(indexing.get("manifest_available", 0)),
        "payloads_indexed": int(indexing.get("manifest_indexed", 0)),
        "payloads_missing": len(missing),
        "missing_with_expected_sha256": len(missing_with_hash),
        "missing_without_expected_sha256": len(missing_without_hash),
        "available_but_not_indexed": len(available_unindexed),
        "hash_verified": len(hash_verified),
        "hash_mismatched": len(hash_mismatched),
        "hash_unverified": len(hash_unverified),
        "hash_error_count": len(hash_errors),
        "missing_paths": missing,
        "missing_with_expected_sha256_paths": missing_with_hash,
        "missing_without_expected_sha256_paths": missing_without_hash,
        "available_but_not_indexed_paths": available_unindexed,
        "hash_verified_paths": hash_verified,
        "hash_mismatched_paths": hash_mismatched,
        "hash_unverified_paths": hash_unverified,
        "hash_errors": hash_errors,
        "interpretation": (
            "Manifest metadata is not proof that an audio payload is present or playable."
        ),
    }


def run_benchmark(
    *,
    sample_root: Path,
    output: Path,
    repeats: int,
    search_limit: int,
    reference_role: str,
) -> dict[str, Any]:
    root = sample_root.expanduser().resolve()
    if not root.is_dir():
        raise NotADirectoryError(root)
    if repeats < 1:
        raise ValueError("repeats must be positive")
    if search_limit < 1:
        raise ValueError("search_limit must be positive")

    before_memory = _process_memory_metrics()
    with tempfile.TemporaryDirectory(prefix="reawarp-m37-library-") as temporary:
        database = Path(temporary) / "library.sqlite3"
        with SampleLibrary(database) as library:
            started = time.perf_counter()
            indexing = library.index_sample_corpus(root)
            indexing_seconds = time.perf_counter() - started
            after_index_memory = _process_memory_metrics()

            references = library.search(role=reference_role, limit=1)
            if not references:
                references = library.search(asset_type="sample", limit=1)
            if not references:
                raise RuntimeError(
                    "The bundled corpus indexed no playable reference asset; "
                    f"index report: {indexing}"
                )
            reference = references[0]

            # One warm-up separates first-query interpreter/SQLite effects from
            # the repeated steady-state timings reported below.
            warmup_results = library.search(
                similar_to=reference.asset_id, limit=search_limit
            )
            timings: list[float] = []
            result_ids: list[str] = []
            for _ in range(repeats):
                search_started = time.perf_counter()
                matches = library.search(
                    similar_to=reference.asset_id, limit=search_limit
                )
                timings.append(time.perf_counter() - search_started)
                ids = [item.asset_id for item in matches]
                if not result_ids:
                    result_ids = ids
                elif ids != result_ids:
                    raise RuntimeError(
                        "Similarity search ordering changed across repeated runs"
                    )

            database_bytes = sum(
                item.stat().st_size
                for item in (
                    database,
                    Path(str(database) + "-wal"),
                    Path(str(database) + "-shm"),
                )
                if item.exists()
            )
            after_search_memory = _process_memory_metrics()

    output.parent.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {
        "benchmark": "M37 available bundled material library",
        "schema_version": 3,
        "environment": {
            "platform": platform.platform(),
            "system": platform.system(),
            "python": platform.python_version(),
            "numpy": np.__version__,
            "is_windows": os.name == "nt",
        },
        "corpus": {
            "root": str(root),
            "discovered_audio_files": int(indexing.get("discovered", 0)),
            "indexed_audio_files": int(indexing.get("indexed", 0)),
            "manifest_assets": int(indexing.get("manifest_assets", 0)),
            "manifest_missing": len(indexing.get("manifest_missing", [])),
            "iro_manifest_availability": _iro_manifest_availability(indexing),
            "index_errors": indexing.get("errors", []),
            "indexed_by_role": indexing.get("by_role", {}),
        },
        "indexing": {
            "elapsed_seconds": float(indexing_seconds),
            "assets_per_second": (
                float(indexing["indexed"] / indexing_seconds)
                if indexing_seconds > 0
                else None
            ),
            "sqlite_database_and_wal_bytes": int(database_bytes),
        },
        "similarity_search": {
            "method": "weighted deterministic audio descriptors",
            "reference_asset_id": reference.asset_id,
            "reference_file": reference.file_name,
            "reference_role": reference.role,
            "warmup_result_count": len(warmup_results),
            "repeats": repeats,
            "result_limit": search_limit,
            "result_count": len(result_ids),
            "result_asset_ids": result_ids,
            "elapsed_seconds": timings,
            "median_seconds": float(statistics.median(timings)),
            "p95_seconds": _percentile(timings, 0.95),
            "minimum_seconds": float(min(timings)),
            "maximum_seconds": float(max(timings)),
        },
        "memory": {
            "working_set_before_bytes": (
                before_memory.get("working_set_bytes") if before_memory else None
            ),
            "working_set_after_indexing_bytes": (
                after_index_memory.get("working_set_bytes") if after_index_memory else None
            ),
            "working_set_after_search_bytes": (
                after_search_memory.get("working_set_bytes") if after_search_memory else None
            ),
            "private_bytes_before": (
                before_memory.get("private_bytes") if before_memory else None
            ),
            "private_bytes_after_indexing": (
                after_index_memory.get("private_bytes") if after_index_memory else None
            ),
            "private_bytes_after_search": (
                after_search_memory.get("private_bytes") if after_search_memory else None
            ),
            "measurement": (
                "Windows PROCESS_MEMORY_COUNTERS_EX via psapi.GetProcessMemoryInfo; "
                "null on non-Windows platforms"
            ),
        },
        "source_integrity": {
            "source_audio_modified": False,
            "database_is_temporary": True,
        },
    }
    output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample-root", type=Path, default=SAMPLE_ROOT)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--search-limit", type=int, default=25)
    parser.add_argument("--reference-role", default="kick")
    parser.add_argument(
        "--require-windows",
        action="store_true",
        help="fail unless the benchmark runs on Windows",
    )
    args = parser.parse_args()
    if args.require_windows and os.name != "nt":
        parser.error("this benchmark was requested with --require-windows")

    report = run_benchmark(
        sample_root=args.sample_root,
        output=args.output,
        repeats=args.repeats,
        search_limit=args.search_limit,
        reference_role=args.reference_role,
    )
    corpus = report["corpus"]
    search = report["similarity_search"]
    iro = corpus["iro_manifest_availability"]
    print(
        "M37 Windows material benchmark · "
        f"{corpus['indexed_audio_files']}/{corpus['discovered_audio_files']} playable audio files · "
        f"IRO WAV payloads {iro['payloads_indexed']} indexed / "
        f"{iro['payloads_available']} available / {iro['payloads_missing']} missing · "
        f"SHA {iro['hash_verified']} verified / {iro['hash_mismatched']} mismatched / "
        f"{iro['hash_unverified']} unverified · "
        f"index {report['indexing']['elapsed_seconds']:.2f}s · "
        f"search median {search['median_seconds']:.4f}s · "
        f"SQLite {report['indexing']['sqlite_database_and_wal_bytes']} bytes"
    )
    if iro["payloads_missing"] or iro["available_but_not_indexed"]:
        print(
            "NOTE: IRO manifest records and playable WAV payload availability are "
            f"reported separately in {args.output}; metadata-only records are not "
            "counted as indexed audio."
        )
    if args.require_windows and not report["environment"]["is_windows"]:
        raise RuntimeError("Windows benchmark unexpectedly ran on a non-Windows host")
    if iro["hash_mismatched"] or iro["hash_error_count"]:
        print(
            "ERROR: IRO payload integrity check failed; "
            f"{iro['hash_mismatched']} expected-hash mismatch(es), "
            f"{iro['hash_error_count']} hash read error(s). Details are in {args.output}"
        )
        return 3
    if corpus["index_errors"]:
        print(
            f"ERROR: {len(corpus['index_errors'])} corpus asset(s) failed indexing; "
            f"full details are in {args.output}"
        )
        return 2
    if corpus["indexed_audio_files"] != corpus["discovered_audio_files"]:
        print(
            "ERROR: the benchmark did not index every discovered supported audio file; "
            f"full details are in {args.output}"
        )
        return 2
    return 0



if __name__ == "__main__":
    raise SystemExit(main())
