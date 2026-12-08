"""Render a short evolving tail from the bounded M24.6 feedback network."""

from __future__ import annotations

import argparse
from pathlib import Path

from reawarp.dsp.feedback_network import feedback_delay_network
from reawarp.export.wav import write_wav

from _common import deterministic_signal


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--sample-rate", type=int, default=22_050)
    args = parser.parse_args()

    output = Path(args.output).expanduser()
    output.mkdir(parents=True, exist_ok=True)
    source = deterministic_signal(args.sample_rate, 2.8, seed=250)
    result = feedback_delay_network(
        source,
        args.sample_rate,
        feedback_gain=0.72,
        input_gain=0.5,
        dry=0.82,
        wet=0.5,
        max_tail_seconds=1.8,
        tail_threshold_db=75.0,
    )
    write_wav(output / "m24_6_dry.wav", source, args.sample_rate)
    write_wav(output / "m24_6_feedback.wav", result.audio, args.sample_rate)
    print(f"wrote M24.6 listening pair to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
