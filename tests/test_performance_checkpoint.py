"""M45 checkpoint persistence and recovery tests."""

import json
from dataclasses import replace
from threading import Event

import pytest

from reawarp.composition.performance import (
    PerformanceBrief,
    PerformanceRecord,
    PerformanceState,
)
from reawarp.core.performance_checkpoint import PerformanceCheckpointStore
from reawarp.variations import project_fingerprint


def _checkpoint_inputs(project):
    fingerprint = project_fingerprint(project)
    brief = PerformanceBrief(
        performance_id="checkpoint-session",
        title="Checkpoint fixture",
        profile="ORGANIC",
        seed=417,
        base_config=project.config.to_dict(),
        duration_seconds=5,
        tempo_bounds=(60, 220),
    )
    state = PerformanceState(
        performance_id=brief.performance_id,
        revision=3,
        status="checkpointed",
        position_beats="7/2",
        decision_index=2,
        decision_ids=("decision-1", "decision-2"),
        seed_counters={"performance/section-1": 2},
        project_fingerprint=fingerprint,
        budget_consumption={"decisions": 2, "sections": 1},
    )
    record = PerformanceRecord(
        performance_id=brief.performance_id,
        brief=brief,
        state=state,
        output_project_fingerprint=fingerprint,
        engine_versions={"reawarp": "0.12.0", "performance": "1"},
        stop_reason="safe_checkpoint",
    )
    return fingerprint, state, record


def test_checkpoint_save_and_latest_load_round_trip_project_and_state(
    small_project, tmp_path
) -> None:
    source_fingerprint, state, record = _checkpoint_inputs(small_project)
    store = PerformanceCheckpointStore()
    root = tmp_path / "performance"

    checkpoint_path = store.save(
        small_project, state, record, root
    )

    assert checkpoint_path.is_dir()
    assert (checkpoint_path / "project" / "project.json").is_file()
    assert (checkpoint_path / "checkpoint.json").is_file()
    assert (root / "latest.json").is_file()
    assert project_fingerprint(small_project) == source_fingerprint

    restored_project, restored_state, restored_record = store.load_latest(root)

    assert project_fingerprint(restored_project) == source_fingerprint
    assert restored_state == state
    assert restored_record == record
    assert restored_project.metadata["performance"]["performance_id"] == (
        "checkpoint-session"
    )


def test_checkpoint_save_is_idempotent_for_identical_revision(
    small_project, tmp_path
) -> None:
    _, state, record = _checkpoint_inputs(small_project)
    store = PerformanceCheckpointStore()
    root = tmp_path / "performance"

    first = store.save(small_project, state, record, root)
    second = store.save(small_project, state, record, root)

    assert first == second
    assert len(list((root / "checkpoints").iterdir())) == 1


def test_cancelled_checkpoint_does_not_publish_latest_or_partial_revision(
    small_project, tmp_path
) -> None:
    _, state, record = _checkpoint_inputs(small_project)
    store = PerformanceCheckpointStore()
    root = tmp_path / "performance"
    cancelled = Event()
    cancelled.set()

    with pytest.raises(RuntimeError, match="cancelled"):
        store.save(
            small_project,
            state,
            record,
            root,
            cancel_event=cancelled,
        )

    assert not (root / "latest.json").exists()
    assert not list((root / "checkpoints").glob("revision-*"))


def test_checkpoint_integrity_rejects_modified_state_sidecar(
    small_project, tmp_path
) -> None:
    _, state, record = _checkpoint_inputs(small_project)
    store = PerformanceCheckpointStore()
    root = tmp_path / "performance"
    checkpoint_path = store.save(small_project, state, record, root)

    payload_path = checkpoint_path / "checkpoint.json"
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    payload["state"]["decision_index"] = 999
    payload_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="checkpoint integrity"):
        store.load_latest(root)


def test_checkpoint_rejects_project_fingerprint_mismatch(
    small_project, tmp_path
) -> None:
    _, state, record = _checkpoint_inputs(small_project)
    store = PerformanceCheckpointStore()
    root = tmp_path / "performance"
    checkpoint_path = store.save(small_project, state, record, root)

    project_json = checkpoint_path / "project" / "project.json"
    project_record = json.loads(project_json.read_text(encoding="utf-8"))
    score_path = checkpoint_path / "project" / project_record["score_file"]
    score_payload = json.loads(score_path.read_text(encoding="utf-8"))
    score_payload["title"] = "Tampered canonical Score"
    score_path.write_text(
        json.dumps(score_payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="project fingerprint"):
        store.load_latest(root)


def test_new_state_at_same_revision_publishes_a_distinct_checkpoint(
    small_project, tmp_path
) -> None:
    _, state, record = _checkpoint_inputs(small_project)
    store = PerformanceCheckpointStore()
    root = tmp_path / "performance"

    first = store.save(small_project, state, record, root)
    completed_state = replace(
        state,
        status="completed",
        stop_reason="policy_complete",
    )
    completed_record = replace(
        record,
        state=completed_state,
        stop_reason="policy_complete",
    )
    second = store.save(
        small_project,
        completed_state,
        completed_record,
        root,
    )

    assert first != second
    _, restored_state, restored_record = store.load_latest(root)
    assert restored_state == completed_state
    assert restored_record == completed_record

def test_checkpoint_store_keeps_only_latest_snapshot_and_omits_derived_master(
    small_project, tmp_path
) -> None:
    _, state, record = _checkpoint_inputs(small_project)
    store = PerformanceCheckpointStore()
    root = tmp_path / "performance"

    first = store.save(small_project, state, record, root)
    assert not (first / "project" / "master.wav").exists()

    next_state = replace(state, revision=state.revision + 1)
    next_record = replace(record, state=next_state)
    second = store.save(small_project, next_state, next_record, root)

    assert second != first
    assert second.is_dir()
    assert not first.exists()
    assert list((root / "checkpoints").glob("revision-*")) == [second]
    _, restored_state, restored_record = store.load_latest(root)
    assert restored_state == next_state
    assert restored_record == next_record


def test_checkpoint_space_preflight_preserves_last_complete_checkpoint(
    small_project, tmp_path, monkeypatch
) -> None:
    from types import SimpleNamespace

    _, state, record = _checkpoint_inputs(small_project)
    store = PerformanceCheckpointStore()
    root = tmp_path / "performance"
    first = store.save(small_project, state, record, root)

    next_state = replace(state, revision=state.revision + 1)
    next_record = replace(record, state=next_state)
    pointer_before = (root / "latest.json").read_text(encoding="utf-8")
    monkeypatch.setattr(
        "reawarp.core.performance_checkpoint.shutil.disk_usage",
        lambda _path: SimpleNamespace(total=100, used=99, free=1),
    )

    with pytest.raises(OSError, match="insufficient free space"):
        store.save(small_project, next_state, next_record, root)

    assert first.is_dir()
    assert (root / "latest.json").read_text(encoding="utf-8") == pointer_before
    _, restored_state, restored_record = store.load_latest(root)
    assert restored_state == state
    assert restored_record == record
    assert list((root / "checkpoints").glob("revision-*")) == [first]

