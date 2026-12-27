"""Deterministic Reawarp generation benchmark used by local and CI smoke runs."""

from __future__ import annotations

import argparse
from typing import Any

import numpy as np

from reawarp.config import GenerationConfig
from reawarp.core.engine import ReawarpEngine

from _common import environment_record, peak_rss_bytes, timed, write_report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--durations", nargs="+", default=["5"])
    parser.add_argument("--palettes", nargs="+", default=["subtractive"])
    parser.add_argument("--sample-rate", type=int, default=22_050)
    parser.add_argument("--seed", type=int, default=20261208)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    results: list[dict[str, Any]] = []
    engine = ReawarpEngine()
    for duration_text in args.durations:
        duration = float(duration_text)
        for palette in args.palettes:
            config = GenerationConfig(
                duration=duration,
                sample_rate=args.sample_rate,
                seed=args.seed,
                synth_palette=palette,
            )
            project, elapsed = timed(lambda: engine.generate(config))
            if project.frame_count != config.frame_count or not project.stems:
                raise RuntimeError("generation returned an incomplete project")
            stem_records = {}
            for name, audio in project.stems.items():
                samples = np.asarray(audio)
                if not np.isfinite(samples).all():
                    raise RuntimeError(
                        f"generated stem {name!r} is non-finite")
                stem_records[name] = {
                    "frames": int(len(samples)),
                    "shape": list(samples.shape),
                    "peak": float(np.max(np.abs(samples))) if samples.size else 0.0,
                }
            results.append(
                {
                    "duration_seconds": duration,
                    "sample_rate": args.sample_rate,
                    "seed": args.seed,
                    "synth_palette": palette,
                    "wall_seconds": elapsed,
                    "real_time_factor": elapsed / duration,
                    "frame_count": project.frame_count,
                    "stem_count": len(project.stems),
                    "stems": stem_records,
                }
            )

    write_report(
        args.output,
        {
            "benchmark": "reawarp_generation",
            "schema_version": 1,
            "environment": environment_record(),
            "peak_rss_bytes": peak_rss_bytes(),
            "results": results,
        },
    )
    for item in results:
        print(
            f"generated {item['duration_seconds']:g}s @ {item['sample_rate']} Hz "
            f"({item['stem_count']} stems) in {item['wall_seconds']:.3f}s"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
