"""Render dry and oversampled nonlinear listening examples."""

from __future__ import annotations

import argparse
from pathlib import Path

from reawarp.dsp.nonlinear import oversampled_waveshaper
from reawarp.export.wav import write_wav

from _common import deterministic_signal


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--sample-rate", type=int, default=22_050)
    args = parser.parse_args()

    output = Path(args.output).expanduser()
    output.mkdir(parents=True, exist_ok=True)
    source = deterministic_signal(args.sample_rate, 2.8, seed=248)
    result = oversampled_waveshaper(
        source,
        args.sample_rate,
        shape="sine_fold",
        drive=3.4,
        oversample=4,
        wet=0.82,
    )
    write_wav(output / "m24_4_dry.wav", source, args.sample_rate)
    write_wav(output / "m24_4_nonlinear.wav", result.audio, args.sample_rate)
    print(f"wrote M24.4 listening pair to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
