"""Command-line importer for HIRO Japanese vocal score interchange."""

from __future__ import annotations

import argparse
from pathlib import Path

from reawarp.score import Score, vocal_events


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="reawarp-import-hiro",
        description=(
            "Import a HIRO eli_lab_musical_score JSON document as a native "
            "Reawarp Score JSON file."
        ),
    )
    parser.add_argument("hiro_score", type=Path, help="input HIRO interchange JSON")
    parser.add_argument(
        "-o", "--output", type=Path, required=True,
        help="output Reawarp score JSON",
    )
    args = parser.parse_args()

    score = Score.from_hiro_file(args.hiro_score)
    output = score.save(args.output)
    print(
        f"Imported {len(vocal_events(score))} HIRO vocal events "
        f"into {output.resolve()}"
    )


if __name__ == "__main__":
    main()
