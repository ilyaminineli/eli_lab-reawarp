"""Render a short dry/processed pair for listening to M24.1 convolution."""

from __future__ import annotations

import argparse
from pathlib import Path

from reawarp.dsp.convolution import convolve_partitioned, design_resonant_ir
from reawarp.export.wav import write_wav

from _common import deterministic_signal


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--sample-rate", type=int, default=48_000)
    args = parser.parse_args()

    output = Path(args.output).expanduser()
    output.mkdir(parents=True, exist_ok=True)
    source = deterministic_signal(args.sample_rate, 2.5, seed=241)
    impulse = design_resonant_ir(
        args.sample_rate,
        0.45,
        [
            {"frequency_hz": 283.0, "gain": 0.72, "decay_seconds": 0.32},
            {"frequency_hz": 733.0, "gain": 0.38, "decay_seconds": 0.24},
            {"frequency_hz": 1_271.0, "gain": 0.24, "decay_seconds": 0.17},
        ],
        seed=242,
        diffuse_noise=0.025,
    )
    rendered = convolve_partitioned(
        source, impulse, args.sample_rate, wet=0.68)
    write_wav(output / "m24_1_dry.wav", source, args.sample_rate)
    write_wav(output / "m24_1_convolution.wav",
              rendered.audio, args.sample_rate)
    print(f"wrote M24.1 listening pair to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
