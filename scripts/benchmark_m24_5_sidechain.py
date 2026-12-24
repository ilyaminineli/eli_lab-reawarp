"""Benchmark M24.5 one-way sidechain envelope routing at selectable durations."""

from __future__ import annotations

import argparse
import math
from typing import Any

import numpy as np

from reawarp.fx_routing import default_fx_routing, render_fx_routing

from _common import (
    deterministic_signal,
    environment_record,
    peak_rss_bytes,
    resource_budget_violations,
    timed,
    write_report,
)


def build_sidechain_fixture(
    sample_rate: int,
    duration_seconds: float,
) -> dict[str, np.ndarray]:
    """Create deterministic kick-detector and continuous target material."""
    frames = max(1, int(round(sample_rate * duration_seconds)))
    kick = np.zeros((frames, 2), dtype=np.float32)
    pulse_frames = max(1, int(round(sample_rate * 0.045)))
    pulse_time = np.arange(pulse_frames, dtype=np.float64) / float(sample_rate)
    pulse = (
        0.92 * np.exp(-pulse_time * 58.0)
        * np.sin(2.0 * np.pi * 67.0 * pulse_time)
    ).astype(np.float32)
    interval = max(1, int(round(sample_rate * 0.5)))
    for onset in range(0, frames, interval):
        count = min(pulse_frames, frames - onset)
        kick[onset:onset + count, 0] = pulse[:count]
        kick[onset:onset + count, 1] = pulse[:count]

    bed = (
        deterministic_signal(sample_rate, duration_seconds, seed=250) * 0.16
    ).astype(np.float32)
    target = np.column_stack((bed, bed * np.float32(0.93))).astype(np.float32)
    return {"kick": kick, "ambience": target}


def render_sidechain_case(
    *,
    sample_rate: int,
    duration_seconds: float,
) -> tuple[dict[str, np.ndarray], dict[str, Any], dict[str, np.ndarray], float]:
    """Render sidechain ducking and enforce M24.5 source/target invariants."""
    stems = build_sidechain_fixture(sample_rate, duration_seconds)
    originals = {name: audio.copy() for name, audio in stems.items()}
    routing = default_fx_routing(tuple(stems))
    routing["sidechains"] = [
        {
            "route_id": "benchmark-kick-to-ambience",
            "source_stem": "kick",
            "target_stem": "ambience",
            "detector_mode": "peak",
            "threshold_db": -24.0,
            "ratio": 8.0,
            "max_reduction_db": 12.0,
            "attack_ms": 2.0,
            "release_ms": 120.0,
            "hysteresis_db": 1.5,
            "control_rate_hz": 1_000.0,
        }
    ]
    rendered, elapsed = timed(
        lambda: render_fx_routing(stems, sample_rate, routing)
    )
    processed, metadata = rendered
    summary = metadata["sidechain_summaries"][0]
    if summary.get("bypassed"):
        raise RuntimeError("M24.5 benchmark sidechain unexpectedly bypassed")
    if float(summary["max_reduction_db"]) <= 0.0:
        raise RuntimeError("M24.5 benchmark produced no sidechain gain reduction")
    if not np.array_equal(processed["kick"], originals["kick"]):
        raise RuntimeError("M24.5 changed the immutable kick detector source")
    if np.array_equal(processed["ambience"], originals["ambience"]):
        raise RuntimeError("M24.5 did not alter the sidechain target")
    if any(not np.isfinite(audio).all() for audio in processed.values()):
        raise RuntimeError("M24.5 returned non-finite audio")
    if any(not np.array_equal(stems[name], audio) for name, audio in originals.items()):
        raise RuntimeError("M24.5 mutated an input source stem")
    return processed, summary, originals, elapsed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--durations", nargs="+", default=["0.15"])
    parser.add_argument("--sample-rate", type=int, default=48_000)
    parser.add_argument("--max-rss-gb", type=float, default=None)
    parser.add_argument("--max-wall-seconds", type=float, default=None)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    for name, value in (
        ("--max-rss-gb", args.max_rss_gb),
        ("--max-wall-seconds", args.max_wall_seconds),
    ):
        if value is not None and (not math.isfinite(value) or value <= 0):
            parser.error(f"{name} must be a finite positive number")

    results: list[dict[str, Any]] = []
    for duration_text in args.durations:
        duration = float(duration_text)
        if not math.isfinite(duration) or duration <= 0:
            parser.error("every --durations value must be finite and positive")
        processed, summary, originals, elapsed = render_sidechain_case(
            sample_rate=args.sample_rate,
            duration_seconds=duration,
        )
        results.append(
            {
                "duration_seconds": duration,
                "sample_rate": args.sample_rate,
                "input_frames": len(originals["kick"]),
                "processing_seconds": elapsed,
                "processing_real_time_factor": elapsed / duration,
                "output_bytes": int(sum(audio.nbytes for audio in processed.values())),
                "sidechain": summary,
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
            "benchmark": "m24_5_sidechain_envelope_routing",
            "schema_version": 1,
            "environment": environment_record(),
            "peak_rss_bytes": peak_rss,
            "resource_budgets": {
                "max_rss_gb": args.max_rss_gb,
                "max_processing_seconds_per_duration": args.max_wall_seconds,
            },
            "budget_passed": not violations,
            "budget_violations": violations,
            "route": {
                "detector_mode": "peak",
                "threshold_db": -24.0,
                "ratio": 8.0,
                "max_reduction_db": 12.0,
                "attack_ms": 2.0,
                "release_ms": 120.0,
                "hysteresis_db": 1.5,
                "control_rate_hz": 1_000.0,
            },
            "results": results,
        },
    )
    for item in results:
        print(
            f"M24.5 {item['duration_seconds']:g}s @ {item['sample_rate']} Hz: "
            f"processing {item['processing_seconds']:.2f}s "
            f"(RTF {item['processing_real_time_factor']:.3f}) · "
            f"max reduction {item['sidechain']['max_reduction_db']:.2f} dB"
        )
    for violation in violations:
        print(f"RESOURCE BUDGET FAILED: {violation}")
    return 2 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
