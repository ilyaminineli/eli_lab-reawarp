"""M36 proposal kernel: approval, staleness, safety and restore invariants."""
from dataclasses import replace
from fractions import Fraction

import pytest

from reawarp.composition.m36_proposals import (
    CreativeProposalService,
    ProposalPolicy,
)
from reawarp.composition.phrases import PhrasePlan, PhraseSpan
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score


def _score():
    events = (
        MusicalEvent("lead-a", "lead", Fraction(0), Fraction(1, 4), "note", pitch=60),
        MusicalEvent("lead-b", "lead", Fraction(3, 2), Fraction(1, 4), "note", pitch=64),
        MusicalEvent("kick-a", "kick", Fraction(5), Fraction(1, 4), "hit"),
    )
    score = Score(title="M36 proposal fixture", events=events)
    phrase = PhraseSpan(
        phrase_id="phrase-a", start_beats=Fraction(0), end_beats=Fraction(4),
        function="presentation", roles=("lead",), event_ids=("lead-a", "lead-b"),
    )
    return PhrasePlan(phrases=(phrase,)).attach_to_score(score)


def test_proposal_requires_policy_permission_and_explicit_approval():
    score = _score()
    service = CreativeProposalService()
    proposal = service.propose_phrase(
        score, "phrase-a", seed=20261209, operation="transposition",
        policy=ProposalPolicy(allowed_operations=("transposition",)),
    )
    validation = service.validate(score, proposal)
    assert validation.valid
    with pytest.raises(ValueError, match="not permitted"):
        service.propose_phrase(
            score, "phrase-a", seed=1, operation="retrograde",
            policy=ProposalPolicy(allowed_operations=("transposition",)),
        )
    with pytest.raises(ValueError, match="only an explicitly approved"):
        service.apply(score, proposal, service.decide(
            score, proposal, decision="reject", decided_at="2026-12-09T00:00:00Z"
        ))


def test_stale_or_unauthorized_proposal_is_rejected_without_mutation():
    score = _score()
    service = CreativeProposalService()
    proposal = service.propose_phrase(
        score, "phrase-a", seed=9, operation="transposition",
        policy=ProposalPolicy(allowed_operations=("transposition",)),
    )
    before = score.to_dict()
    stale = replace(score, title="new revision")
    assert not service.validate(stale, proposal).valid
    assert not service.validate(score, proposal, mutation_allowed=False).valid
    assert score.to_dict() == before
    with pytest.raises(ValueError, match="cannot be decided"):
        service.decide(
            score, proposal, decision="approve", decided_at="2026-12-09T00:00:00Z",
            mutation_allowed=False,
        )


def test_approved_proposal_applies_only_target_phrase_and_restores():
    score = _score()
    service = CreativeProposalService()
    proposal = service.propose_phrase(
        score, "phrase-a", seed=90210, operation="transposition",
        policy=ProposalPolicy(allowed_operations=("transposition",)),
    )
    decision = service.decide(
        score, proposal, decision="approve",
        decided_at="2026-12-09T00:00:00Z", rationale="retain the contour, shift register",
    )
    execution = service.apply(score, proposal, decision)
    assert execution.state == "applied"
    assert score.to_dict() != execution.result_score.to_dict()
    changed = {event.event_id: event for event in execution.result_score.events}
    assert changed["kick-a"].to_dict() == next(
        event.to_dict() for event in score.events if event.event_id == "kick-a"
    )
    assert execution.result_score.metadata["m36_experiment_log"][-1]["decision"]["decision"] == "approve"

    restored = service.restore(execution.result_score, "phrase-a", rationale="undo the experiment")
    assert restored.state == "restored"
    restored_events = {event.event_id: event for event in restored.result_score.events}
    original_events = {event.event_id: event for event in score.events}
    assert restored_events["lead-a"].to_dict() == original_events["lead-a"].to_dict()
    assert restored_events["lead-b"].to_dict() == original_events["lead-b"].to_dict()
    assert restored_events["kick-a"].to_dict() == original_events["kick-a"].to_dict()
    assert len(restored.result_score.metadata["m36_experiment_log"]) == 2


def test_proposal_rejects_unbounded_score_before_candidate_generation():
    score = _score()
    service = CreativeProposalService()
    policy = ProposalPolicy(allowed_operations=("transposition",), max_events=2)
    with pytest.raises(ValueError, match="resource bound"):
        service.propose_phrase(
            score, "phrase-a", seed=7, operation="transposition", policy=policy,
        )
