"""Render an RMS-matched A/B pair for the M24.5 sidechain route."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any

import numpy as np

from reawarp.export.wav import write_wav

from benchmark_m24_5_sidechain import render_sidechain_case
from _common import write_report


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


def _rms(audio: np.ndarray) -> float:
    value = np.asarray(audio, dtype=np.float64)
    if value.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(value))))


def build_matched_level_pair(
    *,
    sample_rate: int,
    duration_seconds: float,
    peak_ceiling: float = 0.98,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Render dry/processed mixes and match RMS without independent limiting."""
    if not math.isfinite(duration_seconds) or duration_seconds <= 0.0:
        raise ValueError("duration_seconds must be finite and positive")
    if not math.isfinite(peak_ceiling) or not 0.1 <= peak_ceiling <= 1.0:
        raise ValueError("peak_ceiling must be between 0.1 and 1.0")

    processed_stems, sidechain_summary, originals, processing_seconds = (
        render_sidechain_case(
            sample_rate=sample_rate,
            duration_seconds=duration_seconds,
        )
    )
    reference = _sum_stems(originals)
    processed = _sum_stems(processed_stems)
    if reference.shape != processed.shape:
        raise RuntimeError("M24.5 dry and processed mixes are not frame-aligned")
    if not np.isfinite(reference).all() or not np.isfinite(processed).all():
        raise RuntimeError("M24.5 listening mixes contain non-finite samples")

    reference_rms = _rms(reference)
    processed_rms_before = _rms(processed)
    if reference_rms <= 0.0 or processed_rms_before <= 0.0:
        raise RuntimeError("M24.5 listening mix must have non-zero RMS")

    match_gain = reference_rms / processed_rms_before
    matched_processed = np.asarray(
        processed * np.float32(match_gain), dtype=np.float32
    )
    reference_peak_before = float(np.max(np.abs(reference)))
    processed_peak_after_match = float(np.max(np.abs(matched_processed)))
    common_peak = max(reference_peak_before, processed_peak_after_match)
    common_safety_gain = (
        min(1.0, peak_ceiling / common_peak) if common_peak > 0.0 else 1.0
    )

    # Apply the same safety gain to both signals: no independent peak
    # normalisation, limiting, or dynamics change is introduced by export.
    reference_out = np.ascontiguousarray(
        reference * np.float32(common_safety_gain), dtype=np.float32
    )
    processed_out = np.ascontiguousarray(
        matched_processed * np.float32(common_safety_gain), dtype=np.float32
    )
    reference_rms_final = _rms(reference_out)
    processed_rms_final = _rms(processed_out)
    rms_delta_db = 20.0 * math.log10(
        max(processed_rms_final, 1e-12) / max(reference_rms_final, 1e-12)
    )
    final_peak = max(
        float(np.max(np.abs(reference_out))),
        float(np.max(np.abs(processed_out))),
    )
    if final_peak > peak_ceiling + 1e-6:
        raise RuntimeError("M24.5 matched-level pair exceeded its peak ceiling")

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
        "level_match": {
            "reference_rms_before": reference_rms,
            "processed_rms_before": processed_rms_before,
            "processed_match_gain_linear": float(match_gain),
            "processed_match_gain_db": 20.0 * math.log10(match_gain),
            "common_safety_gain_linear": float(common_safety_gain),
            "common_safety_gain_db": (
                20.0 * math.log10(common_safety_gain)
                if common_safety_gain > 0.0 else None
            ),
            "reference_rms_after": reference_rms_final,
            "processed_rms_after": processed_rms_final,
            "rms_delta_db_after": float(rms_delta_db),
            "reference_peak_after": float(np.max(np.abs(reference_out))),
            "processed_peak_after": float(np.max(np.abs(processed_out))),
            "peak_ceiling": float(peak_ceiling),
            "common_gain_applied_to_both": True,
        },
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
