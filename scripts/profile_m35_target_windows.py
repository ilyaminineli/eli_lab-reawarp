"""Run the M35 target-Windows long-duration M24.5/M24.6/M25 profile.

The three benchmarks run sequentially in isolated child processes. Optional RSS
and wall-time budgets are passed to every child and each child report is retained.
No universal thresholds are imposed when the budget options are omitted.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable, Sequence

from _common import environment_record, write_report

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_ROOT = REPO_ROOT / "scripts"


def build_benchmark_commands(
    *,
    durations: Sequence[float],
    sample_rate: int,
    output_dir: Path,
    max_rss_gb: float | None = None,
    max_wall_seconds: float | None = None,
    m24_6_max_tail_seconds: float = 1.8,
) -> list[dict[str, Any]]:
    """Create reproducible child commands using the same profile dimensions."""
    duration_args = [str(float(value)) for value in durations]
    common_budget_args: list[str] = []
    if max_rss_gb is not None:
        common_budget_args.extend(["--max-rss-gb", str(float(max_rss_gb))])
    if max_wall_seconds is not None:
        common_budget_args.extend(
            ["--max-wall-seconds", str(float(max_wall_seconds))]
        )

    definitions = (
        (
            "m25_project_archive",
            "benchmark_m25.py",
            [
                "--durations", *duration_args,
                "--sample-rate", str(int(sample_rate)),
                *common_budget_args,
            ],
            "m25-project-archive.json",
        ),
        (
            "m24_5_sidechain",
            "benchmark_m24_5_sidechain.py",
            [
                "--durations", *duration_args,
                "--sample-rate", str(int(sample_rate)),
                *common_budget_args,
            ],
            "m24-5-sidechain.json",
        ),
        (
            "m24_6_feedback_network",
            "benchmark_m24_6_feedback_network.py",
            [
                "--durations", *duration_args,
                "--sample-rate", str(int(sample_rate)),
                "--max-tail-seconds", str(float(m24_6_max_tail_seconds)),
                *common_budget_args,
            ],
            "m24-6-feedback-network.json",
        ),
    )
    commands = []
    for name, script_name, args, report_name in definitions:
        script_path = SCRIPTS_ROOT / script_name
        if not script_path.is_file():
            raise FileNotFoundError(f"missing benchmark runner: {script_path}")
        report_path = output_dir / report_name
        command = [
            sys.executable,
            str(script_path),
            *args,
            "--output",
            str(report_path),
        ]
        commands.append(
            {
                "name": name,
                "script": script_name,
                "command": command,
                "report_path": report_path,
            }
        )
    return commands


def run_target_profile(
    *,
    durations: Sequence[float],
    sample_rate: int,
    output_dir: Path,
    max_rss_gb: float | None = None,
    max_wall_seconds: float | None = None,
    m24_6_max_tail_seconds: float = 1.8,
    require_windows: bool = False,
    command_runner: Callable[..., Any] = subprocess.run,
) -> dict[str, Any]:
    """Run the profile sequentially and preserve every child report/result."""
    if require_windows and sys.platform != "win32":
        raise RuntimeError(
            "--require-windows was supplied but this is not a Windows host"
        )
    if not durations:
        raise ValueError("at least one duration is required")
    normalized_durations = [float(value) for value in durations]
    if any(not math.isfinite(value) or value <= 0.0 for value in normalized_durations):
        raise ValueError("durations must be finite and positive")
    if isinstance(sample_rate, bool) or int(sample_rate) <= 0:
        raise ValueError("sample_rate must be a positive integer")
    for label, value in (
        ("max_rss_gb", max_rss_gb),
        ("max_wall_seconds", max_wall_seconds),
    ):
        if value is not None and (not math.isfinite(value) or value <= 0.0):
            raise ValueError(f"{label} must be a finite positive number")
    if (
        not math.isfinite(m24_6_max_tail_seconds)
        or not 0.0 <= m24_6_max_tail_seconds <= 30.0
    ):
        raise ValueError("m24_6_max_tail_seconds must be between 0 and 30")

    output_dir = output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    children = []
    profile_started = time.perf_counter()
    for item in build_benchmark_commands(
        durations=normalized_durations,
        sample_rate=sample_rate,
        output_dir=output_dir,
        max_rss_gb=max_rss_gb,
        max_wall_seconds=max_wall_seconds,
        m24_6_max_tail_seconds=m24_6_max_tail_seconds,
    ):
        command_record: dict[str, Any] = {
            "name": item["name"],
            "script": item["script"],
            "command": item["command"],
            "report_file": item["report_path"].name,
        }
        try:
            completed = command_runner(
                item["command"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            command_record["exit_code"] = int(completed.returncode)
            command_record["stdout"] = str(completed.stdout or "")
            command_record["stderr"] = str(completed.stderr or "")
        except OSError as exc:
            command_record["exit_code"] = None
            command_record["error"] = str(exc)

        child_report = None
        if item["report_path"].is_file():
            try:
                child_report = json.loads(
                    item["report_path"].read_text(encoding="utf-8")
                )
            except (OSError, json.JSONDecodeError) as exc:
                command_record["report_error"] = str(exc)
        command_record["report"] = child_report
        child_passed = (
            command_record.get("exit_code") == 0
            and isinstance(child_report, dict)
            and child_report.get("budget_passed", True) is True
            and not child_report.get("errors")
            and not child_report.get("index_errors")
        )
        command_record["passed"] = bool(child_passed)
        children.append(command_record)

    violations = [
        f"{item['name']}: "
        + str(
            item.get("error")
            or item.get("report_error")
            or f"benchmark exited {item.get('exit_code')}"
        )
        for item in children
        if not item["passed"]
    ]
    return {
        "benchmark": "m35_target_windows_profile",
        "schema_version": 1,
        "environment": environment_record(),
        "require_windows": bool(require_windows),
        "durations_seconds": normalized_durations,
        "sample_rate": int(sample_rate),
        "budgets": {
            "max_rss_gb_per_child_process": max_rss_gb,
            "max_wall_seconds_per_duration": max_wall_seconds,
            "m24_6_max_tail_seconds": float(m24_6_max_tail_seconds),
        },
        "elapsed_seconds": time.perf_counter() - profile_started,
        "passed": not violations,
        "violations": violations,
        "benchmarks": children,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--durations", nargs="+", type=float, default=[30.0, 180.0])
    parser.add_argument("--sample-rate", type=int, default=48_000)
    parser.add_argument("--max-rss-gb", type=float, default=None)
    parser.add_argument("--max-wall-seconds", type=float, default=None)
    parser.add_argument("--m24-6-max-tail-seconds", type=float, default=1.8)
    parser.add_argument("--require-windows", action="store_true")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    try:
        report = run_target_profile(
            durations=args.durations,
            sample_rate=args.sample_rate,
            output_dir=args.output.expanduser(),
            max_rss_gb=args.max_rss_gb,
            max_wall_seconds=args.max_wall_seconds,
            m24_6_max_tail_seconds=args.m24_6_max_tail_seconds,
            require_windows=args.require_windows,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    report_path = write_report(
        args.output.expanduser() / "m35-target-windows-profile.json",
        report,
    )
    print(
        "M35 target profile · "
        f"{len(report['benchmarks'])} benchmarks · "
        f"{'PASS' if report['passed'] else 'FAIL'} · "
        f"{report['elapsed_seconds']:.2f}s · report {report_path}"
    )
    for violation in report["violations"]:
        print(f"PROFILE FAILED: {violation}")
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
