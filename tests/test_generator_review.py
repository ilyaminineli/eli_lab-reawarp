"""Tests for the Generator M45 review and source/candidate audition surface."""

from types import SimpleNamespace

from PySide6.QtWidgets import QApplication, QDialog

from reawarp.ui.pages.generator_review import GeneratorDevelopmentReviewDialog


def _app():
    return QApplication.instance() or QApplication([])


def _project():
    return SimpleNamespace(
        config=SimpleNamespace(bpm=137.0),
        duration=12.0,
        sample_rate=48_000,
        stems={"kick": object(), "snare": object(), "melody": object()},
    )


def test_review_dialog_exposes_provenance_and_decision_rationale():
    _app()
    decisions = (
        SimpleNamespace(
            decision_index=1,
            operation="develop_phrase",
            operation_version="1",
            target_kind="phrase",
            target_id="phrase-01",
            outcome="applied",
            reason="Increase contrast after the opening statement",
            changed_dimensions=("phrase density", "rhythmic displacement"),
            preserved_dimensions=("tempo", "motif identity"),
            candidate_ids=("candidate-a", "candidate-b"),
            selected_candidate_id="candidate-b",
        ),
    )
    record = SimpleNamespace(
        decisions=decisions,
        stop_reason="Decision budget reached",
        human_review_notes=("Keep the opening motif intact",),
    )
    result = SimpleNamespace(
        state=SimpleNamespace(status="completed", decision_index=1),
        record=record,
        project=_project(),
    )
    dialog = GeneratorDevelopmentReviewDialog(_project(), result)

    details = dialog.details.toPlainText()
    assert "develop_phrase@1" in details
    assert "Increase contrast after the opening statement" in details
    assert "Changed: phrase density, rhythmic displacement" in details
    assert "Preserved: tempo, motif identity" in details
    assert "Selected: candidate-b" in details
    assert "Decision budget reached" in details
    assert "Keep the opening motif intact" in details
    assert dialog.source_summary.text().startswith("SOURCE")
    assert dialog.candidate_summary.text().startswith("DEVELOPED CANDIDATE")
    dialog.close()


def test_review_dialog_auditions_both_versions_and_requires_explicit_review():
    _app()
    result = SimpleNamespace(
        state=SimpleNamespace(status="completed", decision_index=0),
        record=SimpleNamespace(decisions=(), stop_reason="", human_review_notes=()),
        project=_project(),
    )
    dialog = GeneratorDevelopmentReviewDialog(_project(), result)
    requests = []
    dialog.auditionRequested.connect(requests.append)

    dialog.play_source_button.click()
    dialog.play_candidate_button.click()

    assert requests == ["source", "candidate"]
    assert dialog.result() != QDialog.DialogCode.Accepted
    dialog.mark_reviewed_button.click()
    assert dialog.result() == QDialog.DialogCode.Accepted
