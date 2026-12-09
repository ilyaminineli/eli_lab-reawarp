"""End-to-end M25 generation, project-manifest and archive-reopen smoke benchmark."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

from reawarp.config import GenerationConfig
from reawarp.core.engine import ReawarpEngine
from reawarp.core.project import ReawarpProject

from _common import environment_record, peak_rss_bytes, timed, write_report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--durations", nargs="+", default=["5"])
    parser.add_argument("--sample-rate", type=int, default=48_000)
    parser.add_argument("--seed", type=int, default=20261208)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    results: list[dict[str, Any]] = []
    engine = ReawarpEngine()
    for duration_text in args.durations:
        duration = float(duration_text)
        config = GenerationConfig(
            duration=duration,
            sample_rate=args.sample_rate,
            seed=args.seed,
        )
        project, generation_seconds = timed(lambda: engine.generate(config))
        with tempfile.TemporaryDirectory(prefix="reawarp-m25-") as temporary:
            archive_path = Path(temporary) / "project"
            _, export_seconds = timed(lambda: project.export(archive_path))
            reopened, reopen_seconds = timed(
                lambda: ReawarpProject.load(archive_path)
            )
            if reopened.frame_count != config.frame_count:
                raise RuntimeError(
                    "M25 archive reopen changed project frame count")
            if reopened.sample_rate != args.sample_rate:
                raise RuntimeError("M25 archive reopen changed sample rate")
            if reopened.score is None:
                raise RuntimeError(
                    "M25 archive reopen did not restore canonical Score")
            if not (archive_path / "manifest.json").is_file():
                raise RuntimeError("M25 export did not write its manifest")
            for name, audio in reopened.stems.items():
                if len(audio) != config.frame_count or not np.isfinite(audio).all():
                    raise RuntimeError(
                        f"M25 reopened stem {name!r} is invalid")
            results.append(
                {
                    "duration_seconds": duration,
                    "sample_rate": args.sample_rate,
                    "seed": args.seed,
                    "frame_count": project.frame_count,
                    "stem_count": len(project.stems),
                    "generation_seconds": generation_seconds,
                    "export_seconds": export_seconds,
                    "reopen_seconds": reopen_seconds,
                    "reopened_stem_count": len(reopened.stems),
                    "manifest_present": True,
                }
            )

    write_report(
        args.output,
        {
            "benchmark": "m25_project_archive",
            "schema_version": 1,
            "environment": environment_record(),
            "peak_rss_bytes": peak_rss_bytes(),
            "results": results,
        },
    )
    for item in results:
        print(
            f"M25 {item['duration_seconds']:g}s @ {item['sample_rate']} Hz: "
            f"generated/exported/reopened {item['stem_count']} stem(s)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
