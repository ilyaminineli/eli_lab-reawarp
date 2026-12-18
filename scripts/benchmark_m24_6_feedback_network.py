"""Benchmark bounded M24.6 feedback-network processing at selectable durations."""

from __future__ import annotations

import argparse
import math
from typing import Any

import numpy as np

from reawarp.dsp.feedback_network import feedback_delay_network

from _common import (
    deterministic_signal,
    environment_record,
    peak_rss_bytes,
    resource_budget_violations,
    timed,
    write_report,
)


def render_feedback_case(
    *,
    sample_rate: int,
    duration_seconds: float,
    max_tail_seconds: float = 0.15,
) -> dict[str, Any]:
    """Render one repeatable FDN profile and return audio plus diagnostics."""
    source = deterministic_signal(sample_rate, duration_seconds, seed=249)
    result, elapsed = timed(
        lambda: feedback_delay_network(
            source,
            sample_rate,
            feedback_gain=0.64,
            input_gain=0.55,
            dry=0.85,
            wet=0.42,
            max_tail_seconds=max_tail_seconds,
            tail_threshold_db=65.0,
        )
    )
    if not np.isfinite(result.audio).all():
        raise RuntimeError("M24.6 feedback network returned non-finite audio")
    if result.diagnostics["feedback_gain"] > 0.98:
        raise RuntimeError("M24.6 feedback gain exceeded the stability bound")
    if result.diagnostics["stability_margin"] < 0.02:
        raise RuntimeError("M24.6 stability margin fell below 0.02")
    return {
        "audio": result.audio,
        "diagnostics": result.diagnostics,
        "processing_seconds": elapsed,
        "input_frames": len(source),
        "output_frames": len(result.audio),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--durations",
        nargs="+",
        default=None,
        help="one or more input durations in seconds",
    )
    parser.add_argument(
        "--duration",
        type=float,
        action="append",
        dest="legacy_durations",
        help=argparse.SUPPRESS,
    )
    parser.add_argument("--sample-rate", type=int, default=22_050)
    parser.add_argument("--max-tail-seconds", type=float, default=0.15)
    parser.add_argument("--max-rss-gb", type=float, default=None)
    parser.add_argument("--max-wall-seconds", type=float, default=None)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if args.durations is not None and args.legacy_durations:
        parser.error("use either --durations or legacy --duration, not both")
    duration_values = (
        args.durations
        if args.durations is not None
        else args.legacy_durations
        if args.legacy_durations
        else ["0.15"]
    )

    if (
        not math.isfinite(args.max_tail_seconds)
        or not 0.0 <= args.max_tail_seconds <= 30.0
    ):
        parser.error("--max-tail-seconds must be between 0 and 30 seconds")
    for name, value in (
        ("--max-rss-gb", args.max_rss_gb),
        ("--max-wall-seconds", args.max_wall_seconds),
    ):
        if value is not None and (not math.isfinite(value) or value <= 0):
            parser.error(f"{name} must be a finite positive number")

    results: list[dict[str, Any]] = []
    for duration_text in duration_values:
        duration = float(duration_text)
        if not math.isfinite(duration) or duration <= 0:
            parser.error("every --durations value must be finite and positive")
        rendered = render_feedback_case(
            sample_rate=args.sample_rate,
            duration_seconds=duration,
            max_tail_seconds=args.max_tail_seconds,
        )
        results.append(
            {
                "duration_seconds": duration,
                "sample_rate": args.sample_rate,
                "input_frames": rendered["input_frames"],
                "output_frames": rendered["output_frames"],
                "processing_seconds": rendered["processing_seconds"],
                "processing_real_time_factor": rendered["processing_seconds"] / duration,
                "diagnostics": rendered["diagnostics"],
            }
        )

    peak_rss = peak_rss_bytes()
    violations = resource_budget_violations(
        results,
        peak_rss=peak_rss,
        max_rss_gb=args.max_rss_gb,
        max_wall_seconds=args.max_wall_seconds,
        wall_time_key="processing_seconds",
        wall_time_label="processing",
    )
    write_report(
        args.output,
        {
            "benchmark": "m24_6_feedback_network",
            "schema_version": 2,
            "environment": environment_record(),
            "peak_rss_bytes": peak_rss,
            "resource_budgets": {
                "max_rss_gb": args.max_rss_gb,
                "max_processing_seconds_per_duration": args.max_wall_seconds,
            },
            "budget_passed": not violations,
            "budget_violations": violations,
            "max_tail_seconds": args.max_tail_seconds,
            "results": results,
        },
    )
    for item in results:
        print(
            f"M24.6 {item['duration_seconds']:g}s @ {item['sample_rate']} Hz: "
            f"processing {item['processing_seconds']:.2f}s "
            f"(RTF {item['processing_real_time_factor']:.3f}) · "
            f"tail {item['diagnostics']['tail_seconds']:.3f}s"
        )
    for violation in violations:
        print(f"RESOURCE BUDGET FAILED: {violation}")
    return 2 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
