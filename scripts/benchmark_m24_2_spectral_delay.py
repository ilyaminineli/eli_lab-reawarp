"""Benchmark the bounded native M24.2 spectral-delay processor."""

from __future__ import annotations

import argparse

import numpy as np

from reawarp.dsp.spectral_delay import spectral_delay

from _common import deterministic_signal, environment_record, peak_rss_bytes, timed, write_report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=0.15)
    parser.add_argument("--sample-rate", type=int, default=22_050)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    source = deterministic_signal(args.sample_rate, args.duration, seed=242)
    result, elapsed = timed(
        lambda: spectral_delay(
            source,
            args.sample_rate,
            frequency_bands=[
                {
                    "low_hz": 0.0,
                    "high_hz": args.sample_rate / 2.0,
                    "delay_ms": 42.0,
                    "feedback": 0.28,
                    "gain": 0.82,
                }
            ],
            frame_size=512,
            hop_size=128,
            max_tail_seconds=0.35,
        )
    )
    if not np.isfinite(result.audio).all():
        raise RuntimeError("M24.2 spectral delay returned non-finite audio")
    write_report(
        args.output,
        {
            "benchmark": "m24_2_spectral_delay",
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
    print(f"M24.2 spectral delay: {elapsed:.4f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
