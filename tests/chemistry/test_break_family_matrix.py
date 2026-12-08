"""Tests for the reproducible family-wide break audition matrix."""
import csv
import json

import pytest

from reawarp.composition.break_matrix import run_break_family_matrix, select_balanced_breaks
from reawarp.samples.catalog import discover_bundled_breaks


def test_balanced_selection_uses_first_middle_and_last_variants_per_family():
    records = discover_bundled_breaks()
    selected = select_balanced_breaks(records, per_family=3)
    assert len(selected) == 9
    for family in ("org_2", "org_3", "warp_1"):
        items = [item for item in selected if item.family == family]
        available = [item for item in records if item.family == family]
        assert len(items) == 3
        assert items[0].variant == available[0].variant
        assert items[1].variant == available[len(available) // 2].variant
        assert items[2].variant == available[-1].variant


def test_selection_can_include_every_recording_and_filter_families():
    records = discover_bundled_breaks()
    selected = select_balanced_breaks(records, per_family=None)
    org_3 = select_balanced_breaks(records, per_family=2, families=("org_3",))
    assert len(selected) == 85
    assert len(org_3) == 2
    assert {item.family for item in org_3} == {"org_3"}


def test_selection_rejects_unknown_family_and_invalid_count():
    records = discover_bundled_breaks()
    with pytest.raises(ValueError, match="unknown break family"):
        select_balanced_breaks(records, families=("unknown",))
    with pytest.raises(ValueError, match="positive integer"):
        select_balanced_breaks(records, per_family=0)


def test_family_matrix_renders_all_selected_sources_with_one_shared_profile(tmp_path):
    result = run_break_family_matrix(
        tmp_path / "matrix", per_family=3, seed=4312)
    assert result["selected_count"] == 9
    assert result["rendered_count"] == 9
    assert result["failed_count"] == 0
    assert set(result["family_summary"]) == {"org_2", "org_3", "warp_1"}
    assert result["report_path"].is_file()
    assert result["manifest_path"].is_file()
    assert result["csv_path"].is_file()
    assert result["family_summary_path"].is_file()

    manifest = json.loads(result["manifest_path"].read_text(encoding="utf-8"))
    assert manifest["analysis_and_matching_settings"] == {
        "threshold": 0.18, "min_interval_ms": 28.0, "max_fragments": 64,
        "gap_ms": 22.0, "stutter_repeats": 4, "handoff_crossfade_ms": 8.0,
        "peak_ceiling_dbfs": -1.0, "max_makeup_gain_db": 12.0,
        "gate_db": -48.0, "bit_depth": 24,
    }
    assert manifest["method"]["cross_source_level_policy"].startswith(
        "source recordings are not normalised against one another"
    )
    assert all(item["status"] == "rendered" for item in manifest["sources"])
    source_manifests = [
        json.loads(
            (result["output_dir"] / item["relative_manifest"]
             ).read_text(encoding="utf-8")
        )
        for item in manifest["sources"]
    ]
    assert len(source_manifests) == 9
    shared_analysis = {
        key: source_manifests[0]["analysis"][key]
        for key in ("threshold", "min_interval_ms", "max_fragments")
    }
    assert all(
        {
            key: item["analysis"][key]
            for key in ("threshold", "min_interval_ms", "max_fragments")
        } == shared_analysis
        and item["level_matching"]["gate_db"] == -48.0
        and item["level_matching"]["peak_ceiling_dbfs"] == -1.0
        and item["level_matching"]["max_makeup_gain_db"] == 12.0
        for item in source_manifests
    )
    expected_modes = {
        "source_reference", "cutup", "fracture", "stutter_return",
        "reverse_call", "cutup_crossfade",
    }
    assert all(set(item["tracks"]) ==
               expected_modes for item in manifest["sources"])

    with result["csv_path"].open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 54
    assert {row["family"] for row in rows} == {"org_2", "org_3", "warp_1"}
    assert all(row["match_status"] for row in rows)
    report = result["report_path"].read_text(encoding="utf-8")
    assert "Break Family Audition Matrix" in report
    assert "Source reference" in report
    assert "Cutup crossfade" in report
    assert "Open fragment map and lineage report" in report


def test_matrix_never_creates_an_automatic_musical_quality_score(tmp_path):
    result = run_break_family_matrix(
        tmp_path / "matrix-levels", per_family=1, seed="matrix-level-test"
    )
    manifest = json.loads(result["manifest_path"].read_text(encoding="utf-8"))
    assert "No perceptual ranking is inferred" in manifest["note"]
    assert all(
        row["match_status"] in {
            "reference", "matched", "peak-limited", "makeup-limited"
        }
        for row in manifest["rows"]
    )
