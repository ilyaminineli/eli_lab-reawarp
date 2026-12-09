"""CLI for reproducible source-break listening experiments."""

from __future__ import annotations

import argparse
from pathlib import Path

from reawarp.composition.break_lab import run_source_break_listening_lab


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reawarp-break-lab",
        description=(
            "Render a source break, four fragment gestures and one controlled "
            "equal-power handoff comparison as a level-matched listening set."
        ),
    )
    parser.add_argument("input", type=Path,
                        help="source PCM WAV (mono or stereo)")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="output folder (default: output/break-lab/<source-name>)",
    )
    parser.add_argument("--seed", default="4312", help="integer or text seed")
    parser.add_argument(
        "--threshold", type=float, default=0.18,
        help="relative transient threshold (0, 1]",
    )
    parser.add_argument(
        "--min-interval-ms", type=float, default=28.0,
        help="minimum spacing between detected transient boundaries",
    )
    parser.add_argument(
        "--max-fragments", type=int, default=64,
        help="maximum detected source fragments (1–512)",
    )
    parser.add_argument(
        "--gap-ms", type=float, default=22.0,
        help="intentional silence between rupture clusters",
    )
    parser.add_argument(
        "--stutter-repeats", type=int, choices=range(2, 9), default=4,
        help="repeat count for stutter_return (2–8)",
    )
    parser.add_argument(
        "--handoff-crossfade-ms", type=float, default=8.0,
        help="equal-power overlap for the isolated cutup handoff comparison (0–80 ms)",
    )
    parser.add_argument(
        "--peak-ceiling-dbfs", type=float, default=-1.0,
        help="maximum exported sample peak in dBFS (-12 to 0)",
    )
    parser.add_argument(
        "--max-makeup-gain-db", type=float, default=12.0,
        help="maximum normalization boost (0–24 dB)",
    )
    parser.add_argument(
        "--gate-db", type=float, default=-48.0,
        help="active-RMS gate relative to the loudest frame (-90 to -12 dB)",
    )
    parser.add_argument(
        "--bit-depth", type=int, choices=(16, 24), default=24,
        help="PCM WAV bit depth",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    source = args.input.expanduser().resolve()
    output_dir = args.output_dir or (
        Path("output") / "break-lab" / source.stem
    )
    seed: int | str = (
        int(args.seed)
        if str(args.seed).lstrip("-+").isdigit()
        else str(args.seed)
    )
    try:
        result = run_source_break_listening_lab(
            source,
            output_dir,
            seed=seed,
            threshold=args.threshold,
            min_interval_ms=args.min_interval_ms,
            max_fragments=args.max_fragments,
            gap_ms=args.gap_ms,
            stutter_repeats=args.stutter_repeats,
            handoff_crossfade_ms=args.handoff_crossfade_ms,
            peak_ceiling_dbfs=args.peak_ceiling_dbfs,
            max_makeup_gain_db=args.max_makeup_gain_db,
            gate_db=args.gate_db,
            bit_depth=args.bit_depth,
        )
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Break listening lab failed: {exc}") from exc

    print(
        f"Break listening set: {result['fragment_count']} fragments · "
        f"{len(result['tracks'])} renders · "
        f"source {result['source_fingerprint'][:16]}"
    )
    for track in result["tracks"]:
        level = track["level"]
        print(
            f"  {track['label']}: {track['duration_seconds']:.3f}s · "
            f"active RMS {level['active_rms_dbfs']:.2f} dBFS · "
            f"peak {level['peak_dbfs']:.2f} dBFS · "
            f"{level['match_status']}"
        )
    print(f"Report: {result['report_path']}")
    print(f"Manifest: {result['manifest_path']}")


if __name__ == "__main__":
    main()
