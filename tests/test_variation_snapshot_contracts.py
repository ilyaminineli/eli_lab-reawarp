"""Regression coverage for detached, read-only project snapshots."""

import pytest

from reawarp.variations import clone_project, project_fingerprint


def test_readonly_project_clone_is_detached_and_preserves_source(
    small_project,
) -> None:
    source_fingerprint = project_fingerprint(small_project)
    source_stem = small_project.stems["kick"]

    snapshot = clone_project(small_project, readonly=True)

    assert snapshot.stems["kick"] is not source_stem
    assert not snapshot.stems["kick"].flags.writeable
    with pytest.raises(ValueError):
        snapshot.stems["kick"][0, 0] = 0.5
    assert project_fingerprint(small_project) == source_fingerprint
