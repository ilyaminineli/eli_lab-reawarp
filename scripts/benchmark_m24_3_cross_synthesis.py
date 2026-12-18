"""Benchmark the native M24.3 vocoder/cross-synthesis path."""

from __future__ import annotations

import argparse

import numpy as np

from reawarp.dsp.cross_synthesis import vocoder

from _common import deterministic_signal, environment_record, peak_rss_bytes, timed, write_report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=0.15)
    parser.add_argument("--sample-rate", type=int, default=22_050)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    carrier = deterministic_signal(args.sample_rate, args.duration, seed=243)
    modulator = deterministic_signal(args.sample_rate, args.duration, seed=244)
    result, elapsed = timed(
        lambda: vocoder(
            carrier,
            modulator,
            args.sample_rate,
            bands=12,
            frame_size=512,
            hop_size=128,
            attack_ms=4.0,
            release_ms=55.0,
            amount=0.72,
            wet=0.8,
        )
    )
    if not np.isfinite(result.audio).all():
        raise RuntimeError("M24.3 cross-synthesis returned non-finite audio")
    write_report(
        args.output,
        {
            "benchmark": "m24_3_vocoder",
            "schema_version": 1,
            "environment": environment_record(),
            "peak_rss_bytes": peak_rss_bytes(),
            "sample_rate": args.sample_rate,
            "input_frames": len(carrier),
            "output_frames": len(result.audio),
            "wall_seconds": elapsed,
            "diagnostics": result.diagnostics,
        },
    )
    print(f"M24.3 vocoder: {elapsed:.4f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
