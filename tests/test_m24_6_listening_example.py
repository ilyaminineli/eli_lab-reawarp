"""Regression tests for the M24.6 matched-level listening example."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_PATH = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_PATH not in sys.path:
    sys.path.insert(0, SCRIPTS_PATH)

import numpy as np

from render_m24_6_listening_example import build_matched_level_pair


def test_m24_6_listening_pair_matches_rms_and_preserves_the_feedback_tail():
    reference, processed, report = build_matched_level_pair(
        sample_rate=22_050,
        duration_seconds=1.0,
        max_tail_seconds=0.2,
        peak_ceiling=0.95,
    )
    assert reference.shape == processed.shape
    assert reference.shape[0] > round(22_050 * 1.0)
    assert np.isfinite(reference).all()
    assert np.isfinite(processed).all()
    assert abs(report["level_match"]["rms_delta_db_after"]) < 0.02
    assert report["feedback"]["tail_seconds"] <= 0.2
    assert report["feedback"]["stability_margin"] >= 0.02
    assert max(
        report["level_match"]["reference_peak_after"],
        report["level_match"]["processed_peak_after"],
    ) <= 0.95 + 1e-6
