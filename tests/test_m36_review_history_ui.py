"""M36-A3 review history inspector tests."""

import json
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from fractions import Fraction

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from reawarp.composition.m36_proposals import (
    CreativeProposalService,
    ProposalPolicy,
)
from reawarp.composition.m36_reviews import M36ReviewStore
from reawarp.composition.phrases import PhrasePlan, PhraseSpan
from reawarp.core.project import ReawarpProject
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score
from reawarp.ui.pages.m36_review_history import M36ReviewHistoryDialog


def _app():
    return QApplication.instance() or QApplication([])


def _score():
    events = (
        MusicalEvent("lead-a", "lead", Fraction(0), Fraction(1, 4), "note", pitch=60),
        MusicalEvent("lead-b", "lead", Fraction(3, 2), Fraction(1, 4), "note", pitch=64),
    )
    score = Score(
        title="M36 inspector fixture",
        events=events,
        metadata={
            "sample_rate": 22_050,
            "render_stems": ["kick"],
        },
    )
    phrase = PhraseSpan(
        phrase_id="phrase-a",
        start_beats=Fraction(0),
        end_beats=Fraction(4),
        function="presentation",
        roles=("lead",),
        event_ids=("lead-a", "lead-b"),
    )
    return PhrasePlan(phrases=(phrase,)).attach_to_score(score)


def _record_review(project: ReawarpProject):
    score = project.to_score()
    proposal = CreativeProposalService().propose_phrase(
        score,
        "phrase-a",
        seed=1901,
        operation="transposition",
        policy=ProposalPolicy(allowed_operations=("transposition",)),
    )
    decision = CreativeProposalService().decide(
        score,
        proposal,
        decision="reject",
        decided_at="2026-12-18T17:00:00Z",
        rationale="The candidate moves away from the authored rhythmic character.",
    )
    return M36ReviewStore().record_decision(
        project,
        proposal,
        decision,
        context={"workflow": "test", "audition_context": "after_predecessor"},
    )


def test_review_history_dialog_lists_exports_and_deletes_project_review(
    small_project: ReawarpProject, tmp_path, monkeypatch
):
    _app()
    small_project.score = _score()
    review = _record_review(small_project)
    dialog = M36ReviewHistoryDialog(small_project)

    assert dialog.review_list.count() == 1
    assert review["review_id"] in dialog.details.toPlainText()
    assert "after_predecessor" in dialog.details.toPlainText()

    export_path = tmp_path / "reviews.json"
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *_args, **_kwargs: (str(export_path), "JSON files (*.json)"),
    )
    dialog._export()
    exported = json.loads(export_path.read_text(encoding="utf-8"))
    assert exported["format"] == "eli_lab_reawarp_m36_review_export"
    assert exported["records"][0]["review_id"] == review["review_id"]

    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *_args, **_kwargs: QMessageBox.StandardButton.Yes,
    )
    dialog._delete_selected()
    assert dialog.dirty is True
    assert M36ReviewStore().list_reviews(small_project) == ()
    assert dialog.review_list.count() == 0
    assert "export a project archive" in dialog.status.text().lower()

    monkeypatch.setattr(
        QFileDialog,
        "getExistingDirectory",
        lambda *_args, **_kwargs: str(tmp_path),
    )
    loop = QEventLoop()
    dialog.archiveExportFinished.connect(lambda *_args: loop.quit())
    dialog.archiveExportFailed.connect(lambda *_args: loop.quit())
    QTimer.singleShot(0, dialog._export_archive)
    loop.exec()

    archives = list(tmp_path.glob("*_Reawarp_Project*"))
    assert len(archives) == 1
    reopened = ReawarpProject.load(archives[0])
    assert M36ReviewStore().list_reviews(reopened) == ()
    assert dialog.dirty is False
    assert "restorable Reawarp project archive" in dialog.status.text()
    dialog.close()
