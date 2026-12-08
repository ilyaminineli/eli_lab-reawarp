"""Render a multiband spectral-delay listening example."""

from __future__ import annotations

import argparse
from pathlib import Path

from reawarp.dsp.spectral_delay import spectral_delay
from reawarp.export.wav import write_wav

from _common import deterministic_signal


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--sample-rate", type=int, default=22_050)
    args = parser.parse_args()

    output = Path(args.output).expanduser()
    output.mkdir(parents=True, exist_ok=True)
    source = deterministic_signal(args.sample_rate, 2.8, seed=243)
    nyquist = args.sample_rate / 2.0
    result = spectral_delay(
        source,
        args.sample_rate,
        frequency_bands=[
            {"low_hz": 0.0, "high_hz": 480.0, "delay_ms": 115.0,
                "feedback": 0.38, "gain": 0.9},
            {"low_hz": 480.0, "high_hz": 2_400.0,
                "delay_ms": 73.0, "feedback": 0.46, "gain": 0.75},
            {"low_hz": 2_400.0, "high_hz": nyquist,
                "delay_ms": 39.0, "feedback": 0.30, "gain": 0.7},
        ],
        frame_size=1024,
        hop_size=256,
        max_tail_seconds=1.6,
    )
    write_wav(output / "m24_2_dry.wav", source, args.sample_rate)
    write_wav(output / "m24_2_spectral_delay.wav",
              result.audio, args.sample_rate)
    print(f"wrote M24.2 listening pair to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
