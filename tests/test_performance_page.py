"""Qt tests for the M46 Performance workspace."""

from reawarp.ui.pages.performance import PerformancePage
from reawarp.composition.performance import (
    PerformanceDecision,
    PerformanceState,
)
from PySide6.QtWidgets import QApplication
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _app():
    return QApplication.instance() or QApplication([])


def test_performance_page_disables_start_without_chemistry_policy_and_operations():
    _app()
    page = PerformancePage()

    assert page.start_button.isEnabled() is False
    assert page.cancel_button.isEnabled() is False
    assert page.promote_button.isEnabled() is False
    assert "NONE REGISTERED" in page.profile_status.text()
    assert "NONE REGISTERED" in page.operation_status.text()


def test_performance_page_enables_start_only_when_selected_profile_and_operation_exist():
    _app()
    page = PerformancePage()
    page.set_capabilities(("ORGANIC",), ("rhythm_evolution@1",))

    assert page.start_button.isEnabled() is True
    page.profile.setCurrentText("FRACTURED")
    assert page.start_button.isEnabled() is False
    page.profile.setCurrentText("ORGANIC")
    assert page.start_button.isEnabled() is True


def test_performance_page_requires_loaded_project_for_from_material():
    _app()
    page = PerformancePage()
    page.set_capabilities(("ORGANIC",), ("rhythm_evolution@1",))

    page.source_mode.setCurrentIndex(
        page.source_mode.findData("from_material"))
    assert page.source_mode.currentData() == "from_scratch"
    assert page.start_button.isEnabled() is True

    page.set_source_available(True)
    page.source_mode.setCurrentIndex(
        page.source_mode.findData("from_material"))
    assert page.source_mode.currentData() == "from_material"
    assert page.start_button.isEnabled() is True


def test_performance_page_serializes_setup_with_bounds_and_constraints():
    _app()
    page = PerformancePage()
    page.set_capabilities(("ORGANIC",), ("rhythm_evolution@1",))
    page.title.setText("Fractured room")
    page.profile.setCurrentText("ORGANIC")
    page.duration.setValue(180.0)
    page.bpm.setValue(132.5)
    page.seed.setValue(90210)
    page.chaos.setValue(0.8)
    page.density.setValue(0.7)
    page.mutation.setValue(0.6)
    page.space.setValue(0.9)
    page.pinned_motifs.setText("motif-a, motif-b")
    page.frozen_phrases.setText("phrase-3")
    locked = next(
        page.locked_roles.item(index)
        for index in range(page.locked_roles.count())
        if page.locked_roles.item(index).data(256) == "kick"
    )
    from PySide6.QtCore import Qt
    locked.setCheckState(Qt.CheckState.Checked)

    payload = page.brief_payload()
    payload["performance_id"] = "ui-session"

    from reawarp.composition.performance import PerformanceBrief
    brief = PerformanceBrief.from_dict(payload)

    assert brief.duration_seconds == 180.0
    assert brief.base_config["bpm"] == 132.5
    assert brief.chaos == 0.8
    assert brief.pinned_motif_ids == ("motif-a", "motif-b")
    assert brief.frozen_phrase_ids == ("phrase-3",)
    assert brief.locked_roles == ("kick",)


def test_performance_page_displays_actual_state_and_decision_history():
    _app()
    page = PerformancePage()
    state = PerformanceState(
        performance_id="page-session",
        revision=4,
        status="generating",
        current_section_id="section-2",
        current_phrase_id="phrase-3",
        position_beats="37/8",
        decision_index=1,
        decision_ids=("action-1",),
    )
    decision = PerformanceDecision(
        performance_id="page-session",
        action_id="action-1",
        decision_index=1,
        target_kind="phrase",
        target_id="phrase-3",
        operation="develop_phrase",
        operation_version="1",
        reason="Continue the phrase.",
        source_revision=3,
        source_fingerprint="a" * 64,
        parameters={"amount": 0.2},
        seed_stream="performance/section-2/phrase-3/develop",
        seed=90210,
        changed_dimensions=("rhythm",),
        preserved_dimensions=("motif_identity",),
    )

    page.set_state(state, decision)

    assert page.session_status.text() == "GENERATING"
    assert page.position_status.text() == "37/8 beats"
    assert page.section_status.text() == "section-2"
    assert page.phrase_status.text() == "phrase-3"
    assert page.decision_history.count() == 1
    assert "develop_phrase@1" in page.decision_history.item(0).text()


def test_performance_page_emits_start_cancel_resume_and_promote_actions(tmp_path):
    _app()
    page = PerformancePage()
    page.set_capabilities(("ORGANIC",), ("rhythm_evolution@1",))
    started = []
    cancelled = []
    resumed = []
    promoted = []
    page.startRequested.connect(started.append)
    page.cancelRequested.connect(lambda: cancelled.append(True))
    page.resumeRequested.connect(resumed.append)
    page.promoteRequested.connect(lambda: promoted.append(True))

    page.start_button.click()
    assert len(started) == 1
    assert started[0]["profile"] == "ORGANIC"

    page.set_busy(True)
    page.cancel_button.click()
    assert cancelled == [True]

    (tmp_path / "latest.json").write_text("{}", encoding="utf-8")
    page.checkpoint_path.setText(str(tmp_path))
    page.set_busy(False)
    page.resume_button.click()
    assert resumed == [str(tmp_path)]

    page.promote_button.setEnabled(True)
    page.promote_button.click()
    assert promoted == [True]


def test_performance_page_emits_from_material_setup_for_controller_fingerprint_injection():
    _app()
    page = PerformancePage()
    page.set_source_available(True)
    page.set_capabilities(("ORGANIC",), ("rhythm_evolution@1",))
    page.source_mode.setCurrentIndex(
        page.source_mode.findData("from_material"))
    emitted = []
    page.startRequested.connect(emitted.append)

    page.start_button.click()

    assert len(emitted) == 1
    assert emitted[0]["source_mode"] == "from_material"
    assert "source_project_fingerprint" not in emitted[0]


def test_performance_page_accepts_string_checkpoint_path_on_resume_result(tmp_path):
    from types import SimpleNamespace

    _app()
    page = PerformancePage()
    state = PerformanceState(
        performance_id="resume-page-session",
        status="completed",
        stop_reason="policy_complete",
    )
    record = SimpleNamespace(decisions=())
    result = SimpleNamespace(
        state=state,
        record=record,
        checkpoint_path=str(tmp_path / "checkpoints" /
                            "revision-00000000-123456789012-000000-abcdefabcdef"),
    )

    page.set_result(result)

    assert page.checkpoint_path.text() == str(tmp_path)


def test_performance_page_accepts_builtin_policy_and_phrase_operation_capabilities():
    from reawarp.composition.performance_policies import (
        register_builtin_performance_policies,
    )
    from reawarp.composition.performance_providers import PerformancePolicyRegistry
    from reawarp.core.performance_operations import (
        register_builtin_performance_operations,
    )
    from reawarp.core.performance_runner import PerformanceOperationRegistry

    _app()
    policies = PerformancePolicyRegistry()
    operations = PerformanceOperationRegistry()
    register_builtin_performance_policies(policies)
    register_builtin_performance_operations(operations)
    page = PerformancePage()
    page.set_capabilities(
        policies.available_profiles(), operations.available_operations()
    )

    assert len(policies.available_profiles()) == 8
    assert "develop_phrase@1" in operations.available_operations()
    assert page.start_button.isEnabled()
    assert "ORGANIC" in page.profile_status.text()
    assert "develop_phrase@1" in page.operation_status.text()


def test_performance_page_preserves_large_seed_in_decision_history_item_data():
    import json
    from PySide6.QtCore import Qt

    _app()
    seed = 17_322_655_897_690_397_300
    page = PerformancePage()
    state = PerformanceState(
        performance_id="large-seed-session",
        status="generating",
        decision_index=1,
    )
    decision = PerformanceDecision(
        performance_id="large-seed-session",
        action_id="large-seed-action",
        decision_index=1,
        target_kind="phrase",
        target_id="phrase-01",
        operation="develop_phrase",
        operation_version="1",
        reason="Exercise lossless Qt history storage.",
        source_revision=0,
        source_fingerprint="0" * 64,
        parameters={"nested": {"candidate_seed": seed}},
        seed_stream="performance/large-seed",
        seed=seed,
        changed_dimensions=("rhythm",),
    )

    page.set_state(state, decision)

    item = page.decision_history.item(0)
    payload = item.data(Qt.ItemDataRole.UserRole)
    assert isinstance(payload, str)
    restored = json.loads(payload)
    assert restored == decision.to_dict()
    assert restored["seed"] == seed
    assert restored["parameters"]["nested"]["candidate_seed"] == seed
    page.close()

def test_performance_page_exposes_audition_only_after_a_result_is_available():
    from types import SimpleNamespace

    _app()
    page = PerformancePage()
    assert not page.audition_button.isEnabled()

    result = SimpleNamespace(
        state=PerformanceState(
            performance_id="audition-session",
            status="completed",
            decision_index=0,
            stop_reason="policy_complete",
        ),
        record=SimpleNamespace(decisions=()),
        checkpoint_path=None,
        checkpoint_error=None,
    )
    page.set_result(result)

    requested = []
    page.auditionRequested.connect(lambda: requested.append(True))
    assert page.audition_button.isEnabled()
    assert "offline render ready" in page.status.text()
    page.audition_button.click()
    assert requested == [True]

    page.set_initial_state(PerformanceState(
        performance_id="next-session",
        status="validating",
    ))
    assert not page.audition_button.isEnabled()
    page.close()

def test_performance_page_keeps_completed_output_auditionable_when_checkpoint_fails():
    from types import SimpleNamespace

    _app()
    page = PerformancePage()
    result = SimpleNamespace(
        state=PerformanceState(
            performance_id="uncheckpointed-session",
            status="completed",
            decision_index=2,
            stop_reason="policy_complete",
        ),
        record=SimpleNamespace(decisions=()),
        checkpoint_path=None,
        checkpoint_error="OSError: [Errno 28] No space left on device",
    )

    page.set_result(result)

    assert page.audition_button.isEnabled()
    assert page.promote_button.isEnabled()
    assert "checkpoint was NOT saved" in page.status.text()
    assert "No space left on device" in page.status.text()
    page.close()

