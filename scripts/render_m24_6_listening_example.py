"""Render an RMS-matched A/B pair from the bounded M24.6 feedback network."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any

import numpy as np

from reawarp.dsp.feedback_network import feedback_delay_network
from reawarp.export.wav import write_wav

from _common import deterministic_signal, match_rms_pair, write_report


def build_matched_level_pair(
    *,
    sample_rate: int,
    duration_seconds: float = 2.8,
    max_tail_seconds: float = 1.8,
    peak_ceiling: float = 0.98,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Render a dry reference and bounded feedback tail at matched RMS."""
    if not math.isfinite(duration_seconds) or duration_seconds <= 0.0:
        raise ValueError("duration_seconds must be finite and positive")
    if (
        not math.isfinite(max_tail_seconds)
        or not 0.0 <= max_tail_seconds <= 30.0
    ):
        raise ValueError("max_tail_seconds must be between 0 and 30 seconds")

    source = deterministic_signal(sample_rate, duration_seconds, seed=250)
    result = feedback_delay_network(
        source,
        sample_rate,
        feedback_gain=0.72,
        input_gain=0.5,
        dry=0.82,
        wet=0.5,
        max_tail_seconds=max_tail_seconds,
        tail_threshold_db=75.0,
    )
    if not np.isfinite(result.audio).all():
        raise RuntimeError("M24.6 feedback render contains non-finite samples")
    reference_out, processed_out, level_match = match_rms_pair(
        source,
        result.audio,
        peak_ceiling=peak_ceiling,
    )
    diagnostics = result.diagnostics
    if diagnostics["stability_margin"] < 0.02:
        raise RuntimeError("M24.6 feedback stability margin is below 0.02")
    report = {
        "benchmark": "m24_6_matched_level_listening_pair",
        "schema_version": 1,
        "sample_rate": int(sample_rate),
        "source_duration_seconds": float(duration_seconds),
        "max_tail_seconds": float(max_tail_seconds),
        "output_duration_seconds": (
            level_match["frame_count"] / float(sample_rate)
        ),
        "feedback": diagnostics,
        "level_match": level_match,
    }
    return reference_out, processed_out, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--sample-rate", type=int, default=22_050)
    parser.add_argument("--duration", type=float, default=2.8)
    parser.add_argument("--max-tail-seconds", type=float, default=1.8)
    parser.add_argument("--peak-ceiling", type=float, default=0.98)
    args = parser.parse_args()

    reference, processed, report = build_matched_level_pair(
        sample_rate=args.sample_rate,
        duration_seconds=args.duration,
        max_tail_seconds=args.max_tail_seconds,
        peak_ceiling=args.peak_ceiling,
    )
    output = args.output.expanduser()
    output.mkdir(parents=True, exist_ok=True)
    reference_path = write_wav(
        output / "m24_6_dry_reference.wav", reference, args.sample_rate
    )
    processed_path = write_wav(
        output / "m24_6_feedback_rms_matched.wav", processed, args.sample_rate
    )
    report["files"] = {
        "reference": reference_path.name,
        "feedback": processed_path.name,
    }
    report_path = write_report(output / "m24_6_listening_report.json", report)
    print(
        "M24.6 listening pair · "
        f"{args.duration:g}s source @ {args.sample_rate} Hz · "
        f"{report['output_duration_seconds']:.2f}s incl. tail · "
        f"{report['level_match']['rms_delta_db_after']:+.4f} dB RMS mismatch · "
        f"tail {report['feedback']['tail_seconds']:.3f}s · report {report_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
