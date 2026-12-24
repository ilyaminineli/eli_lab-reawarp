"""M36-A3 project-scoped review log and archive round-trip tests."""

from fractions import Fraction
from dataclasses import replace

import pytest

from reawarp.composition.m36_proposals import (
    CreativeProposalService,
    ProposalPolicy,
    score_fingerprint,
)
from reawarp.composition.m36_reviews import (
    M36_REVIEW_METADATA_KEY,
    M36ReviewStore,
)
from reawarp.composition.phrases import PhrasePlan, PhraseSpan
from reawarp.core.project import ReawarpProject
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score
from reawarp.variations import project_fingerprint


def _score():
    events = (
        MusicalEvent("lead-a", "lead", Fraction(0), Fraction(1, 4), "note", pitch=60),
        MusicalEvent("lead-b", "lead", Fraction(3, 2), Fraction(1, 4), "note", pitch=64),
        MusicalEvent("kick-a", "kick", Fraction(5), Fraction(1, 4), "hit"),
    )
    score = Score(
        title="M36 review fixture",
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


def _proposal(score, seed):
    return CreativeProposalService().propose_phrase(
        score,
        "phrase-a",
        seed=seed,
        operation="transposition",
        policy=ProposalPolicy(allowed_operations=("transposition",)),
    )


def test_review_store_round_trips_approved_rejected_and_execution_records(
    small_project: ReawarpProject, tmp_path
):
    score = _score()
    small_project.score = score
    source_score = score.to_dict()
    source_fingerprint = score_fingerprint(score)
    source_project_fingerprint = project_fingerprint(small_project)
    service = CreativeProposalService()
    store = M36ReviewStore()

    approved_proposal = _proposal(score, 1201)
    approved = service.decide(
        score,
        approved_proposal,
        decision="approve",
        decided_at="2026-12-18T16:00:00Z",
        rationale="retain the rhythm; test a register change",
        decided_by="creator",
    )
    approved_record = store.record_decision(
        small_project,
        approved_proposal,
        approved,
        context={
            "task": "phrase A/B",
            "scope": "predecessor + phrase + successor",
            "level_matched": True,
        },
    )
    execution = service.apply(score, approved_proposal, approved)
    linked_record = store.link_execution(
        small_project, approved_record["review_id"], execution
    )
    assert linked_record["execution"]["state"] == "applied"
    assert "proposal" not in linked_record["execution"]
    assert "freeze" in linked_record["execution"]
    assert "m36_experiment_log" not in execution.result_score.metadata
    duplicate = store.record_decision(
        small_project,
        approved_proposal,
        approved,
        context={
            "task": "phrase A/B",
            "scope": "predecessor + phrase + successor",
            "level_matched": True,
        },
    )
    assert duplicate["review_id"] == approved_record["review_id"]
    assert len(store.list_reviews(small_project)) == 1

    rejected_proposal = _proposal(score, 1202)
    rejected = service.decide(
        score,
        rejected_proposal,
        decision="reject",
        decided_at="2026-12-18T16:01:00Z",
        rationale="the change weakens the intended contour",
        decided_by="creator",
    )
    rejected_record = store.record_decision(
        small_project,
        rejected_proposal,
        rejected,
        context={"task": "same contextual audition", "level_matched": True},
    )

    assert score.to_dict() == source_score
    assert score_fingerprint(small_project.to_score()) == source_fingerprint
    assert project_fingerprint(small_project) == source_project_fingerprint
    assert [item["status"] for item in store.list_reviews(small_project)] == [
        "approved",
        "rejected",
    ]

    exported = store.export_reviews(small_project)
    assert exported["schema_version"] == 1
    assert exported["records"][0]["execution"]["result_fingerprint"] == (
        execution.result_fingerprint
    )

    destination = small_project.export(tmp_path / "m36-review-project")
    reopened = ReawarpProject.load(destination)
    assert reopened.score is not None
    assert reopened.score.to_dict() == source_score
    assert store.list_reviews(reopened) == store.list_reviews(small_project)
    assert store.export_reviews(reopened) == exported
    assert store.get_review(reopened, rejected_record["review_id"])["status"] == (
        "rejected"
    )


def test_review_store_deletes_only_the_selected_record_and_exports_detached_data(
    small_project: ReawarpProject
):
    score = _score()
    small_project.score = score
    service = CreativeProposalService()
    store = M36ReviewStore()

    records = []
    for seed in (1301, 1302):
        proposal = _proposal(score, seed)
        decision = service.decide(
            score,
            proposal,
            decision="reject",
            decided_at=f"2026-12-18T16:0{seed - 1300}:00Z",
            rationale="not selected",
        )
        records.append(store.record_decision(small_project, proposal, decision))

    detached = store.list_reviews(small_project)
    detached[0]["context"]["tampered"] = True
    exported = store.export_reviews(small_project)
    exported["records"][0]["context"]["tampered"] = True
    assert "tampered" not in store.list_reviews(small_project)[0]["context"]

    assert store.delete_review(small_project, records[0]["review_id"]) is True
    assert store.delete_review(small_project, records[0]["review_id"]) is False
    assert store.get_review(small_project, records[0]["review_id"]) is None
    remaining = store.list_reviews(small_project)
    assert len(remaining) == 1
    assert remaining[0]["review_id"] == records[1]["review_id"]


def test_review_store_rejects_stale_decisions_and_unknown_schema(
    small_project: ReawarpProject
):
    score = _score()
    small_project.score = score
    service = CreativeProposalService()
    store = M36ReviewStore()
    proposal = _proposal(score, 1401)
    decision = service.decide(
        score,
        proposal,
        decision="approve",
        decided_at="2026-12-18T16:10:00Z",
    )

    small_project.score = replace(score, title="new Score revision")
    with pytest.raises(ValueError, match="cannot be recorded"):
        store.record_decision(small_project, proposal, decision)

    small_project.score = score
    small_project.metadata[M36_REVIEW_METADATA_KEY] = {
        "schema_version": 99,
        "records": [],
    }
    with pytest.raises(ValueError, match="unsupported M36 review log schema"):
        store.list_reviews(small_project)


def test_review_store_appends_restore_to_the_same_approved_lineage(
    small_project: ReawarpProject, tmp_path
):
    score = _score()
    small_project.score = score
    service = CreativeProposalService()
    store = M36ReviewStore()
    proposal = _proposal(score, 1501)
    decision = service.decide(
        score,
        proposal,
        decision="approve",
        decided_at="2026-12-18T16:20:00Z",
        rationale="approve phrase transformation",
    )
    review = store.record_decision(small_project, proposal, decision)

    applied = service.apply(score, proposal, decision)
    store.link_execution(small_project, review["review_id"], applied)

    # The desktop renderer adds a report after the symbolic Score operation.
    # Restoration must follow the exact M28 freeze/proposal lineage, not fail
    # because this render-only metadata changes the Score fingerprint.
    rendered_score = replace(
        applied.result_score,
        metadata={
            **applied.result_score.metadata,
            "m18_score_automation": {"renderer": "ScoreRenderer"},
        },
    )
    small_project.score = rendered_score
    restored = service.restore(
        small_project.to_score(), "phrase-a", rationale="restore original motif"
    )
    assert restored.proposal_id == proposal.proposal_id
    store.link_execution(small_project, review["review_id"], restored)
    small_project.score = restored.result_score

    saved = store.get_review(small_project, review["review_id"])
    assert saved is not None
    assert saved["execution"]["state"] == "restored"
    assert [item["state"] for item in saved["execution_history"]] == [
        "applied",
        "restored",
    ]
    assert saved["execution_history"][0]["result_fingerprint"] == (
        applied.result_fingerprint
    )
    assert saved["execution_history"][1]["source_fingerprint"] == (
        score_fingerprint(rendered_score)
    )
    assert saved["execution_history"][1]["source_fingerprint"] != (
        applied.result_fingerprint
    )

    destination = small_project.export(tmp_path / "m36-restoration-history")
    reopened = ReawarpProject.load(destination)
    restored_review = store.get_review(reopened, review["review_id"])
    assert restored_review == saved
    restored_events = {event.event_id: event for event in reopened.to_score().events}
    original_events = {event.event_id: event for event in score.events}
    assert {
        key: value.to_dict() for key, value in restored_events.items()
    } == {
        key: value.to_dict() for key, value in original_events.items()
    }
