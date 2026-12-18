"""End-to-end M25 generation, project-manifest and archive-reopen benchmark."""

from __future__ import annotations

import argparse
import math
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np

from reawarp.config import GenerationConfig
from reawarp.core.engine import ReawarpEngine
from reawarp.core.project import ReawarpProject

from _common import environment_record, peak_rss_bytes, timed, write_report


def resource_budget_violations(
    results: list[dict[str, Any]],
    *,
    peak_rss: int | None,
    max_rss_gb: float | None,
    max_wall_seconds: float | None,
) -> list[str]:
    """Evaluate optional per-duration round-trip and process RSS budgets."""
    violations: list[str] = []
    if max_wall_seconds is not None:
        for item in results:
            measured = float(item["roundtrip_wall_seconds"])
            if measured > max_wall_seconds:
                violations.append(
                    f"{item['duration_seconds']:g}s round-trip took "
                    f"{measured:.2f}s (budget {max_wall_seconds:.2f}s)"
                )
    if max_rss_gb is not None:
        if peak_rss is None:
            violations.append(
                "peak RSS measurement is unavailable; cannot evaluate "
                f"{max_rss_gb:.2f} GiB budget"
            )
        else:
            budget_bytes = max_rss_gb * (1024 ** 3)
            if peak_rss > budget_bytes:
                violations.append(
                    f"peak RSS was {peak_rss / (1024 ** 3):.2f} GiB "
                    f"(budget {max_rss_gb:.2f} GiB)"
                )
    return violations


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--durations", nargs="+", default=["5"])
    parser.add_argument("--sample-rate", type=int, default=48_000)
    parser.add_argument("--seed", type=int, default=20261208)
    parser.add_argument(
        "--max-rss-gb",
        type=float,
        default=None,
        help="optional maximum process peak resident memory in GiB",
    )
    parser.add_argument(
        "--max-wall-seconds",
        type=float,
        default=None,
        help=(
            "optional maximum end-to-end generation/export/reopen wall time "
            "for each requested duration"
        ),
    )
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    for name, value in (
        ("--max-rss-gb", args.max_rss_gb),
        ("--max-wall-seconds", args.max_wall_seconds),
    ):
        if value is not None and (not math.isfinite(value) or value <= 0):
            parser.error(f"{name} must be a finite positive number")

    results: list[dict[str, Any]] = []
    engine = ReawarpEngine()
    for duration_text in args.durations:
        duration = float(duration_text)
        config = GenerationConfig(
            duration=duration,
            sample_rate=args.sample_rate,
            seed=args.seed,
        )
        roundtrip_started = time.perf_counter()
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
        roundtrip_wall_seconds = time.perf_counter() - roundtrip_started
        results.append(
            {
                "duration_seconds": duration,
                "sample_rate": args.sample_rate,
                "seed": args.seed,
                "frame_count": project.frame_count,
                "stem_count": len(project.stems),
                "generation_seconds": generation_seconds,
                "generation_real_time_factor": (
                    generation_seconds / duration if duration > 0 else None
                ),
                "export_seconds": export_seconds,
                "reopen_seconds": reopen_seconds,
                "roundtrip_wall_seconds": roundtrip_wall_seconds,
                "roundtrip_real_time_factor": (
                    roundtrip_wall_seconds / duration if duration > 0 else None
                ),
                "reopened_stem_count": len(reopened.stems),
                "manifest_present": True,
            }
        )

    peak_rss = peak_rss_bytes()
    violations = resource_budget_violations(
        results,
        peak_rss=peak_rss,
        max_rss_gb=args.max_rss_gb,
        max_wall_seconds=args.max_wall_seconds,
    )
    write_report(
        args.output,
        {
            "benchmark": "m25_project_archive",
            "schema_version": 2,
            "environment": environment_record(),
            "peak_rss_bytes": peak_rss,
            "resource_budgets": {
                "max_rss_gb": args.max_rss_gb,
                "max_roundtrip_wall_seconds_per_duration": args.max_wall_seconds,
            },
            "budget_passed": not violations,
            "budget_violations": violations,
            "results": results,
        },
    )
    for item in results:
        print(
            f"M25 {item['duration_seconds']:g}s @ {item['sample_rate']} Hz: "
            f"generation RTF {item['generation_real_time_factor']:.3f} · "
            f"round-trip {item['roundtrip_wall_seconds']:.2f}s "
            f"(RTF {item['roundtrip_real_time_factor']:.3f}) · "
            f"{item['stem_count']} stem(s)"
        )
    for violation in violations:
        print(f"RESOURCE BUDGET FAILED: {violation}")
    if violations:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
