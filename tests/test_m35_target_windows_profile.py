"""Contracts for the sequential M35 target-Windows benchmark wrapper."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

SCRIPTS_PATH = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_PATH not in sys.path:
    sys.path.insert(0, SCRIPTS_PATH)

from profile_m35_target_windows import (
    build_benchmark_commands,
    run_target_profile,
)


def test_target_profile_builds_all_three_benchmarks_with_identical_dimensions(
    tmp_path,
):
    commands = build_benchmark_commands(
        durations=(30.0, 180.0),
        sample_rate=48_000,
        output_dir=tmp_path,
        max_rss_gb=4.0,
        max_wall_seconds=240.0,
        m24_6_max_tail_seconds=1.8,
    )
    assert [item["name"] for item in commands] == [
        "m25_project_archive",
        "m24_5_sidechain",
        "m24_6_feedback_network",
    ]
    for item in commands:
        command = item["command"]
        assert "--durations" in command
        duration_index = command.index("--durations")
        assert command[duration_index + 1:duration_index + 3] == [
            "30.0", "180.0"
        ]
        assert command[command.index("--sample-rate") + 1] == "48000"
        assert command[command.index("--max-rss-gb") + 1] == "4.0"
        assert command[command.index("--max-wall-seconds") + 1] == "240.0"


def test_target_profile_runs_each_child_and_keeps_child_reports(tmp_path):
    calls = []

    def fake_runner(command, *, cwd, capture_output, text, check):
        calls.append(command)
        output = Path(command[command.index("--output") + 1])
        output.write_text(
            json.dumps({
                "benchmark": Path(command[1]).stem,
                "budget_passed": True,
            }),
            encoding="utf-8",
        )
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    report = run_target_profile(
        durations=(0.15,),
        sample_rate=22_050,
        output_dir=tmp_path,
        command_runner=fake_runner,
    )
    assert len(calls) == 3
    assert report["passed"] is True
    assert [item["name"] for item in report["benchmarks"]] == [
        "m25_project_archive",
        "m24_5_sidechain",
        "m24_6_feedback_network",
    ]
    assert all(item["passed"] for item in report["benchmarks"])
    assert all(item["report"]["budget_passed"] for item in report["benchmarks"])


def test_target_profile_fails_aggregate_if_any_child_budget_fails(tmp_path):
    def fake_runner(command, **kwargs):
        output = Path(command[command.index("--output") + 1])
        passing = Path(command[1]).name != "benchmark_m24_6_feedback_network.py"
        output.write_text(
            json.dumps({"budget_passed": passing}),
            encoding="utf-8",
        )
        return SimpleNamespace(
            returncode=0 if passing else 2,
            stdout="",
            stderr="budget exceeded" if not passing else "",
        )

    report = run_target_profile(
        durations=(30.0, 180.0),
        sample_rate=48_000,
        output_dir=tmp_path,
        command_runner=fake_runner,
    )
    assert report["passed"] is False
    assert len(report["violations"]) == 1
    assert report["benchmarks"][-1]["passed"] is False
