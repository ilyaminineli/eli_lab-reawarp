"""M24.6 feedback-network benchmark contract tests."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_PATH = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_PATH not in sys.path:
    sys.path.insert(0, SCRIPTS_PATH)

import numpy as np

from benchmark_m24_6_feedback_network import render_feedback_case


def test_m24_6_benchmark_fixture_is_finite_and_respects_tail_cap():
    result = render_feedback_case(
        sample_rate=22_050,
        duration_seconds=0.5,
        max_tail_seconds=0.1,
    )
    assert np.isfinite(result["audio"]).all()
    assert result["diagnostics"]["stability_margin"] >= 0.02
    assert result["diagnostics"]["tail_seconds"] <= 0.1


def test_m24_6_cli_accepts_the_existing_singular_duration_option(
    monkeypatch, tmp_path
):
    import json

    from benchmark_m24_6_feedback_network import main

    output = tmp_path / "m24-6-legacy-duration.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "benchmark_m24_6_feedback_network.py",
            "--duration",
            "0.15",
            "--sample-rate",
            "22050",
            "--max-tail-seconds",
            "0.1",
            "--output",
            str(output),
        ],
    )
    assert main() == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["results"][0]["duration_seconds"] == 0.15
    assert report["budget_passed"] is True
