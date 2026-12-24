"""Benchmark the native M24.4 oversampled nonlinear processor."""

from __future__ import annotations

import argparse

import numpy as np

from reawarp.dsp.nonlinear import oversampled_waveshaper

from _common import deterministic_signal, environment_record, peak_rss_bytes, timed, write_report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=0.15)
    parser.add_argument("--sample-rate", type=int, default=22_050)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    source = deterministic_signal(args.sample_rate, args.duration, seed=247)
    result, elapsed = timed(
        lambda: oversampled_waveshaper(
            source,
            args.sample_rate,
            shape="tanh",
            drive=3.2,
            oversample=4,
            wet=0.85,
        )
    )
    if not np.isfinite(result.audio).all():
        raise RuntimeError(
            "M24.4 nonlinear processor returned non-finite audio")
    write_report(
        args.output,
        {
            "benchmark": "m24_4_oversampled_nonlinear",
            "schema_version": 1,
            "environment": environment_record(),
            "peak_rss_bytes": peak_rss_bytes(),
            "sample_rate": args.sample_rate,
            "input_frames": len(source),
            "output_frames": len(result.audio),
            "wall_seconds": elapsed,
            "diagnostics": result.diagnostics,
        },
    )
    print(f"M24.4 nonlinear processor: {elapsed:.4f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
