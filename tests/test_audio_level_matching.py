"""Shared RMS audio-matching helper regression tests."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_PATH = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_PATH not in sys.path:
    sys.path.insert(0, SCRIPTS_PATH)

import numpy as np
import pytest

from _common import match_rms_pair


def test_rms_match_pair_pads_tails_and_matches_level_before_export():
    reference = np.array([0.2, -0.2, 0.4, -0.4], dtype=np.float32)
    processed = np.array([0.1, -0.1, 0.3, -0.3, 0.2, -0.2], dtype=np.float32)
    ref, wet, report = match_rms_pair(
        reference, processed, peak_ceiling=0.9
    )
    assert ref.shape == wet.shape == (6, 1)
    assert np.all(ref[4:] == 0.0)
    assert abs(report["rms_delta_db_after"]) < 0.02
    assert max(report["reference_peak_after"], report["processed_peak_after"]) <= 0.9
    assert report["common_gain_applied_to_both"] is True


@pytest.mark.parametrize(
    "reference,processed",
    [
        (np.zeros(8, dtype=np.float32), np.ones(8, dtype=np.float32)),
        (np.ones(8, dtype=np.float32), np.zeros(8, dtype=np.float32)),
    ],
)
def test_rms_match_pair_rejects_silent_reference_or_processed(reference, processed):
    with pytest.raises(ValueError, match="non-zero RMS"):
        match_rms_pair(reference, processed)
