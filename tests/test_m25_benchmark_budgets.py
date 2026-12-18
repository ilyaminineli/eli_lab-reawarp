"""M25 target-machine benchmark resource-budget contract tests."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_PATH = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_PATH not in sys.path:
    sys.path.insert(0, SCRIPTS_PATH)

from _common import peak_rss_bytes
from benchmark_m25 import resource_budget_violations


def test_m25_roundtrip_wall_budget_is_evaluated_per_duration():
    results = [
        {"duration_seconds": 30.0, "roundtrip_wall_seconds": 42.0},
        {"duration_seconds": 180.0, "roundtrip_wall_seconds": 190.0},
    ]
    failures = resource_budget_violations(
        results,
        peak_rss=1_000_000_000,
        max_rss_gb=2.0,
        max_wall_seconds=180.0,
    )
    assert len(failures) == 1
    assert failures[0].startswith("180s round-trip took")


def test_m25_peak_rss_budget_fails_when_exceeded():
    failures = resource_budget_violations(
        [{"duration_seconds": 5.0, "roundtrip_wall_seconds": 4.0}],
        peak_rss=3 * (1024 ** 3),
        max_rss_gb=2.5,
        max_wall_seconds=None,
    )
    assert len(failures) == 1
    assert "peak RSS was 3.00 GiB" in failures[0]


def test_m25_rss_budget_fails_closed_when_measurement_is_unavailable():
    failures = resource_budget_violations(
        [{"duration_seconds": 5.0, "roundtrip_wall_seconds": 4.0}],
        peak_rss=None,
        max_rss_gb=2.5,
        max_wall_seconds=None,
    )
    assert len(failures) == 1
    assert "measurement is unavailable" in failures[0]


def test_m25_optional_budgets_do_not_change_unbudgeted_measurements():
    failures = resource_budget_violations(
        [{"duration_seconds": 180.0, "roundtrip_wall_seconds": 30.0}],
        peak_rss=None,
        max_rss_gb=None,
        max_wall_seconds=None,
    )
    assert failures == []


def test_peak_rss_measurement_is_available_in_ci_environment():
    value = peak_rss_bytes()
    if sys.platform == "win32":
        assert value is not None and value > 0
    else:
        assert value is None or value > 0
