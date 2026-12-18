"""Regression coverage for project export, manifest validation and reopening."""

import numpy as np

from reawarp.core.project import ReawarpProject
from reawarp.variations import project_fingerprint


def test_project_export_reopens_with_score_and_aligned_source_stems(
    small_project: ReawarpProject, tmp_path
) -> None:
    source_fingerprint = project_fingerprint(small_project)
    source_stem = small_project.stems["kick"].copy()

    destination = small_project.export(tmp_path / "portable-project")
    reopened = ReawarpProject.load(destination)

    assert (destination / "manifest.json").is_file()
    assert reopened.sample_rate == small_project.sample_rate
    assert reopened.frame_count == small_project.frame_count
    assert reopened.config.to_dict() == small_project.config.to_dict()
    assert reopened.score is not None
    assert reopened.score.to_dict() == small_project.to_score().to_dict()
    assert reopened.stems["kick"].shape == source_stem.shape
    assert np.isfinite(reopened.stems["kick"]).all()
    assert np.array_equal(small_project.stems["kick"], source_stem)
    assert project_fingerprint(small_project) == source_fingerprint
