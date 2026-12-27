"""CLI for balanced family-wide break listening matrices."""
from __future__ import annotations

import argparse
from pathlib import Path

from reawarp.composition.break_matrix import run_break_family_matrix


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reawarp-break-matrix",
        description=(
            "Render a balanced source-break audition matrix across the bundled "
            "org_2, org_3 and warp_1 families."
        ),
    )
    parser.add_argument("--output-dir", type=Path,
                        default=Path("output") / "break-family-matrix",
                        help="matrix output folder")
    parser.add_argument("--per-family", type=int, default=3,
                        help="evenly spaced recordings per family (default: 3)")
    parser.add_argument("--all-recordings", action="store_true",
                        help="render every recording in samples/Breaks")
    parser.add_argument("--family", action="append", dest="families",
                        choices=("org_2", "org_3", "warp_1"),
                        help="limit to a family; repeat to select multiple")
    parser.add_argument("--seed", default="4312",
                        help="shared integer or text root seed")
    parser.add_argument("--threshold", type=float, default=0.18)
    parser.add_argument("--min-interval-ms", type=float, default=28.0)
    parser.add_argument("--max-fragments", type=int, default=64)
    parser.add_argument("--gap-ms", type=float, default=22.0)
    parser.add_argument("--stutter-repeats", type=int,
                        choices=range(2, 9), default=4)
    parser.add_argument("--handoff-crossfade-ms", type=float, default=8.0)
    parser.add_argument("--peak-ceiling-dbfs", type=float, default=-1.0)
    parser.add_argument("--max-makeup-gain-db", type=float, default=12.0)
    parser.add_argument("--gate-db", type=float, default=-48.0)
    parser.add_argument("--bit-depth", type=int, choices=(16, 24), default=24)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    seed: int | str = (
        int(args.seed)
        if str(args.seed).lstrip("-+").isdigit()
        else str(args.seed)
    )
    try:
        result = run_break_family_matrix(
            args.output_dir,
            per_family=None if args.all_recordings else args.per_family,
            families=args.families,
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
        raise SystemExit(f"Break-family matrix failed: {exc}") from exc

    print(
        f"Break-family matrix · {result['rendered_count']}/{result['selected_count']} "
        f"recordings rendered · {result['failed_count']} failed"
    )
    for family, summary in result["family_summary"].items():
        print(
            f"  {family}: {summary['rendered_count']}/{summary['selected_count']} rendered · "
            f"mean {summary['mean_fragment_count']:.1f} fragments"
        )
    print(f"HTML matrix: {result['report_path']}")
    print(f"CSV: {result['csv_path']}")
    print(f"Manifest: {result['manifest_path']}")


if __name__ == "__main__":
    main()
