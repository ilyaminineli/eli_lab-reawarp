"""M36-A3 Phrase Workbench review controls."""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from fractions import Fraction

from PySide6.QtWidgets import QApplication

from reawarp.composition.phrases import (
    PhrasePlan,
    PhraseSpan,
    build_phrase_candidate_batch,
)
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score
from reawarp.ui.pages.phrase_workbench import PhraseWorkbenchPage


def _app():
    return QApplication.instance() or QApplication([])


def _score_with_phrase():
    events = (
        MusicalEvent("lead-a", "lead", Fraction(0), Fraction(1, 4), "note", pitch=60),
        MusicalEvent("lead-b", "lead", Fraction(3, 2), Fraction(1, 4), "note", pitch=64),
    )
    score = Score(title="M36 UI fixture", events=events)
    phrase = PhraseSpan(
        phrase_id="phrase-a",
        start_beats=Fraction(0),
        end_beats=Fraction(4),
        function="presentation",
        roles=("lead",),
        event_ids=("lead-a", "lead-b"),
    )
    return PhrasePlan(phrases=(phrase,)).attach_to_score(score)


def test_phrase_workbench_reject_action_emits_selected_candidate_and_rationale():
    _app()
    score = _score_with_phrase()
    batch = build_phrase_candidate_batch(
        score,
        "phrase-a",
        count=1,
        root_seed=911,
        operations=("transposition",),
    )
    page = PhraseWorkbenchPage()
    page.set_score(score, selected_phrase_id="phrase-a")
    page.set_candidates(list(batch.candidates))
    page.selection_notes.setPlainText("The transformation loses the intended contour.")

    emitted = []
    page.rejectRequested.connect(
        lambda candidate_id, rationale: emitted.append((candidate_id, rationale))
    )
    assert page.reject_button.isEnabled()
    page.reject_button.click()

    assert emitted == [(
        batch.candidates[0].candidate_id,
        "The transformation loses the intended contour.",
    )]
    page.close()


def test_phrase_workbench_reject_action_is_disabled_without_a_candidate():
    _app()
    page = PhraseWorkbenchPage()
    page.set_score(_score_with_phrase(), selected_phrase_id="phrase-a")
    page.set_candidates([])
    assert page.reject_button.isEnabled() is False
    page.close()
