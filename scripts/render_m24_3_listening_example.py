"""Render a dry carrier and its M24.3 vocoder transformation."""

from __future__ import annotations

import argparse
from pathlib import Path

from reawarp.dsp.cross_synthesis import vocoder
from reawarp.export.wav import write_wav

from _common import deterministic_signal


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--sample-rate", type=int, default=22_050)
    args = parser.parse_args()

    output = Path(args.output).expanduser()
    output.mkdir(parents=True, exist_ok=True)
    carrier = deterministic_signal(args.sample_rate, 2.8, seed=245)
    modulator = deterministic_signal(args.sample_rate, 2.8, seed=246)
    result = vocoder(
        carrier,
        modulator,
        args.sample_rate,
        bands=24,
        frame_size=1024,
        hop_size=256,
        attack_ms=5.0,
        release_ms=75.0,
        amount=0.8,
        max_band_gain=8.0,
        wet=0.85,
    )
    write_wav(output / "m24_3_carrier.wav", carrier, args.sample_rate)
    write_wav(output / "m24_3_vocoder.wav", result.audio, args.sample_rate)
    print(f"wrote M24.3 listening pair to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
