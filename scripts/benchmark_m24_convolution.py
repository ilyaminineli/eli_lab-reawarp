"""Benchmark the native M24.1 partitioned convolution reference."""

from __future__ import annotations

import argparse
from typing import Any

import numpy as np

from reawarp.dsp.convolution import convolve_partitioned, design_resonant_ir

from _common import deterministic_signal, environment_record, peak_rss_bytes, timed, write_report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--durations", nargs="+", default=["0.15"])
    parser.add_argument("--ir-durations", nargs="+", default=["0.05"])
    parser.add_argument("--sample-rates", nargs="+",
                        type=int, default=[22_050])
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    results: list[dict[str, Any]] = []
    for sample_rate in args.sample_rates:
        for duration in args.durations:
            for ir_duration in args.ir_durations:
                source = deterministic_signal(sample_rate, float(duration))
                impulse = design_resonant_ir(
                    sample_rate,
                    float(ir_duration),
                    [
                        {"frequency_hz": 317.0, "gain": 0.7, "decay_seconds": 0.21},
                        {"frequency_hz": 811.0, "gain": 0.32, "decay_seconds": 0.12},
                        {"frequency_hz": 1_407.0, "gain": 0.18,
                            "decay_seconds": 0.08},
                    ],
                    seed=2401,
                    diffuse_noise=0.015,
                )
                result, elapsed = timed(
                    lambda: convolve_partitioned(
                        source, impulse, sample_rate, wet=0.65
                    )
                )
                if not np.isfinite(result.audio).all():
                    raise RuntimeError(
                        "M24.1 convolution returned non-finite audio")
                results.append(
                    {
                        "sample_rate": sample_rate,
                        "input_seconds": float(duration),
                        "ir_seconds": float(ir_duration),
                        "input_frames": len(source),
                        "output_frames": len(result.audio),
                        "wall_seconds": elapsed,
                        "diagnostics": result.diagnostics,
                    }
                )

    write_report(
        args.output,
        {
            "benchmark": "m24_1_partitioned_convolution",
            "schema_version": 1,
            "environment": environment_record(),
            "peak_rss_bytes": peak_rss_bytes(),
            "results": results,
        },
    )
    print(f"M24.1 convolution: {len(results)} case(s) passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
