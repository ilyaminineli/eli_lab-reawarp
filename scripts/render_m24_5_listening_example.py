"""Render an RMS-matched A/B pair for the M24.5 sidechain route."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any

import numpy as np

from reawarp.export.wav import write_wav

from benchmark_m24_5_sidechain import render_sidechain_case
from _common import match_rms_pair, write_report


def _sum_stems(stems: dict[str, np.ndarray]) -> np.ndarray:
    if not stems:
        raise ValueError("M24.5 listening fixture produced no stems")
    arrays = [np.asarray(audio, dtype=np.float32) for audio in stems.values()]
    first_shape = arrays[0].shape
    if len(first_shape) != 2 or first_shape[1] not in {1, 2}:
        raise ValueError("M24.5 listening stems must be mono or stereo")
    if any(audio.shape != first_shape for audio in arrays):
        raise ValueError("M24.5 listening stems must have matching shapes")
    return np.sum(np.stack(arrays, axis=0), axis=0, dtype=np.float32)


def build_matched_level_pair(
    *,
    sample_rate: int,
    duration_seconds: float,
    peak_ceiling: float = 0.98,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Render dry/processed mixes and match RMS without independent limiting."""
    if not math.isfinite(duration_seconds) or duration_seconds <= 0.0:
        raise ValueError("duration_seconds must be finite and positive")

    processed_stems, sidechain_summary, originals, processing_seconds = (
        render_sidechain_case(
            sample_rate=sample_rate,
            duration_seconds=duration_seconds,
        )
    )
    reference_out, processed_out, level_match = match_rms_pair(
        _sum_stems(originals),
        _sum_stems(processed_stems),
        peak_ceiling=peak_ceiling,
    )
    report = {
        "benchmark": "m24_5_matched_level_listening_pair",
        "schema_version": 1,
        "sample_rate": int(sample_rate),
        "duration_seconds": float(duration_seconds),
        "processing_seconds": float(processing_seconds),
        "processing_real_time_factor": (
            float(processing_seconds) / float(duration_seconds)
        ),
        "route": sidechain_summary,
        "level_match": level_match,
    }
    return reference_out, processed_out, report

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=2.8)
    parser.add_argument("--sample-rate", type=int, default=48_000)
    parser.add_argument("--peak-ceiling", type=float, default=0.98)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    reference, processed, report = build_matched_level_pair(
        sample_rate=args.sample_rate,
        duration_seconds=args.duration,
        peak_ceiling=args.peak_ceiling,
    )
    output = args.output.expanduser()
    output.mkdir(parents=True, exist_ok=True)
    reference_path = write_wav(
        output / "m24_5_dry_reference.wav", reference, args.sample_rate
    )
    processed_path = write_wav(
        output / "m24_5_sidechain_rms_matched.wav", processed, args.sample_rate
    )
    report["files"] = {
        "reference": reference_path.name,
        "sidechain": processed_path.name,
    }
    report_path = write_report(output / "m24_5_listening_report.json", report)
    print(
        "M24.5 listening pair · "
        f"{args.duration:g}s @ {args.sample_rate} Hz · "
        f"{report['level_match']['rms_delta_db_after']:+.4f} dB RMS mismatch · "
        f"max duck {report['route']['max_reduction_db']:.2f} dB · "
        f"report {report_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
