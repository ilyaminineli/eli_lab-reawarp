"""Benchmark the fixed-topology, bounded M24.6 feedback network."""

from __future__ import annotations

import argparse

import numpy as np

from reawarp.dsp.feedback_network import feedback_delay_network

from _common import deterministic_signal, environment_record, peak_rss_bytes, timed, write_report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=0.15)
    parser.add_argument("--sample-rate", type=int, default=22_050)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    source = deterministic_signal(args.sample_rate, args.duration, seed=249)
    result, elapsed = timed(
        lambda: feedback_delay_network(
            source,
            args.sample_rate,
            feedback_gain=0.64,
            input_gain=0.55,
            dry=0.85,
            wet=0.42,
            max_tail_seconds=0.15,
            tail_threshold_db=65.0,
        )
    )
    if not np.isfinite(result.audio).all():
        raise RuntimeError("M24.6 feedback network returned non-finite audio")
    if result.diagnostics["feedback_gain"] > 0.98:
        raise RuntimeError("M24.6 feedback gain exceeded the stability bound")
    if result.diagnostics["stability_margin"] < 0.02:
        raise RuntimeError("M24.6 stability margin fell below 0.02")
    write_report(
        args.output,
        {
            "benchmark": "m24_6_feedback_network",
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
    print(f"M24.6 feedback network: {elapsed:.4f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
