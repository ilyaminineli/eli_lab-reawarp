"""M25 target-machine benchmark resource-budget contract tests."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_PATH = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_PATH not in sys.path:
    sys.path.insert(0, SCRIPTS_PATH)

from _common import peak_rss_bytes, resource_budget_violations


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


def test_shared_budget_helper_supports_dsp_processing_time_labels():
    failures = resource_budget_violations(
        [
            {"duration_seconds": 30.0, "processing_seconds": 12.0},
            {"duration_seconds": 180.0, "processing_seconds": 14.0},
        ],
        peak_rss=1_000_000_000,
        max_rss_gb=None,
        max_wall_seconds=13.0,
        wall_time_key="processing_seconds",
        wall_time_label="processing",
    )
    assert failures == ["180s processing took 14.00s (budget 13.00s)"]


def test_m24_5_and_m24_6_processing_profiles_can_be_budgeted_separately():
    sidechain_failures = resource_budget_violations(
        [{"duration_seconds": 30.0, "processing_seconds": 18.0}],
        peak_rss=1_500_000_000,
        max_rss_gb=2.0,
        max_wall_seconds=15.0,
        wall_time_key="processing_seconds",
        wall_time_label="processing",
    )
    fdn_failures = resource_budget_violations(
        [{"duration_seconds": 180.0, "processing_seconds": 70.0}],
        peak_rss=2_500_000_000,
        max_rss_gb=2.0,
        max_wall_seconds=75.0,
        wall_time_key="processing_seconds",
        wall_time_label="processing",
    )
    assert sidechain_failures == [
        "30s processing took 18.00s (budget 15.00s)"
    ]
    assert fdn_failures == [
        "peak RSS was 2.33 GiB (budget 2.00 GiB)"
    ]
