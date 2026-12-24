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
    assert execution.provenance["decision"]["decision"] == "approve"
    assert execution.provenance["decision"]["rationale"] == (
        "retain the contour, shift register"
    )
    assert execution.provenance["freeze"]["proposal_id"] == proposal.proposal_id
    assert execution.result_score.metadata["m28_phrase_freezes"]["phrase-a"][
        "proposal_id"
    ] == proposal.proposal_id
    assert "m36_experiment_log" not in execution.result_score.metadata

    restored = service.restore(execution.result_score, "phrase-a", rationale="undo the experiment")
    assert restored.state == "restored"
    assert restored.provenance["state"] == "restored"
    assert restored.provenance["proposal_id"] == proposal.proposal_id
    assert restored.provenance["rationale"] == "undo the experiment"
    assert "m36_experiment_log" not in restored.result_score.metadata
    restored_events = {event.event_id: event for event in restored.result_score.events}
    original_events = {event.event_id: event for event in score.events}
    assert restored_events["lead-a"].to_dict() == original_events["lead-a"].to_dict()
    assert restored_events["lead-b"].to_dict() == original_events["lead-b"].to_dict()
    assert restored_events["kick-a"].to_dict() == original_events["kick-a"].to_dict()
    assert "m36_experiment_log" not in restored.result_score.metadata


def test_proposal_rejects_unbounded_score_before_candidate_generation():
    score = _score()
    service = CreativeProposalService()
    policy = ProposalPolicy(allowed_operations=("transposition",), max_events=2)
    with pytest.raises(ValueError, match="resource bound"):
        service.propose_phrase(
            score, "phrase-a", seed=7, operation="transposition", policy=policy,
        )



def test_authored_value_distinguishes_unknown_declined_and_not_applicable():
    from reawarp.composition.m36_proposals import AuthoredValue

    values = (
        AuthoredValue.unknown(note="not established"),
        AuthoredValue.declined(note="creator chose not to disclose"),
        AuthoredValue.not_applicable(note="not relevant to this work"),
        AuthoredValue.specified("rising contour"),
    )
    restored = tuple(AuthoredValue.from_dict(item.to_dict()) for item in values)
    assert restored == values
    assert [item.state for item in restored] == [
        "unknown", "declined", "not_applicable", "specified"
    ]
    assert restored[0].value is None
    assert restored[1].value is None
    assert restored[2].value is None
    with pytest.raises(ValueError, match="must not carry an inferred value"):
        AuthoredValue(state="declined", value="guessed value")


def test_authored_identity_contract_rejects_change_to_preserved_dimension():
    from reawarp.composition.m36_proposals import (
        AuthoredValue,
        CreativeProposalService,
        IdentityDimension,
        IdentitySpec,
    )

    score = _score()
    proposal = CreativeProposalService().propose_phrase(
        score,
        "phrase-a",
        seed=73,
        operation="transposition",
        policy=ProposalPolicy(allowed_operations=("transposition",)),
        identity_spec=IdentitySpec(
            identity_id="identity-a",
            subject_ref="phrase-a",
            authored_by="creator",
            dimensions=(
                IdentityDimension(
                    "pitch",
                    AuthoredValue.specified("melodic contour"),
                    permission="preserve",
                ),
                IdentityDimension(
                    "rhythm",
                    AuthoredValue.specified("uneven pulse"),
                    permission="preserve",
                ),
            ),
        ),
    )
    validation = CreativeProposalService().validate(score, proposal)
    assert not validation.valid
    assert any("pitch" in item for item in validation.errors)
    assert proposal.identity_delta.invariant_violations == ("pitch",)
    assert proposal.identity_delta.preserved == ("rhythm",)


def test_explicit_identity_break_and_unknown_dimensions_are_reported_separately():
    from reawarp.composition.m36_proposals import (
        AuthoredValue,
        CreativeProposalService,
        IdentityDimension,
        IdentitySpec,
    )

    score = _score()
    proposal = CreativeProposalService().propose_phrase(
        score,
        "phrase-a",
        seed=74,
        operation="transposition",
        policy=ProposalPolicy(allowed_operations=("transposition",)),
        identity_spec=IdentitySpec(
            identity_id="identity-b",
            subject_ref="phrase-a",
            dimensions=(
                IdentityDimension(
                    "pitch",
                    AuthoredValue.specified("melodic contour"),
                    permission="may_vary",
                ),
                IdentityDimension(
                    "register",
                    AuthoredValue.specified("middle register"),
                    permission="may_break",
                ),
                IdentityDimension(
                    "rhythm",
                    AuthoredValue.unknown(),
                    permission="preserve",
                ),
                IdentityDimension(
                    "cultural association",
                    AuthoredValue.declined(),
                    permission="unspecified",
                ),
            ),
        ),
    )
    validation = CreativeProposalService().validate(score, proposal)
    delta = proposal.identity_delta
    assert validation.valid
    assert delta.changed == ("pitch",)
    assert delta.explicitly_broken == ("register",)
    assert delta.preserved == ("rhythm",)
    assert delta.uncertain == ("cultural association",)
    assert any("cultural association" in item for item in validation.warnings)
    payload = proposal.to_dict()
    assert payload["identity_delta"] == delta.to_dict()
    assert payload["authored_context"]["identity"]["dimensions"][3][
        "authored_value"
    ]["state"] == "declined"


def test_proposal_keeps_realisation_observation_and_interpretation_distinct():
    from reawarp.composition.m36_proposals import (
        AuthoredIntent,
        AuthoredValue,
        CreativeProposalService,
        InterpretationRecord,
        ObservationRecord,
        RealisationSpec,
        score_fingerprint,
    )

    score = _score()
    fingerprint = score_fingerprint(score)
    observation = ObservationRecord(
        observation_id="obs-a",
        subject_ref="phrase-a",
        source_revision=fingerprint,
        observation_kind="listening",
        method="contextual A/B audition",
        findings={"listener_note": "contour remains recognisable"},
        context=AuthoredValue.specified({
            "task": "phrase with predecessor and successor",
            "level_matched": True,
        }),
        uncertainty={"listener_note": "single reviewer"},
        limitations=("one listening session",),
        observed_by="reviewer-1",
        observed_at="2026-12-18T15:00:00Z",
    )
    intent = AuthoredIntent(
        intent_id="intent-a",
        work_ref="project-a",
        statement=AuthoredValue.specified(
            "retain the motif's rhythmic identity while changing its register"
        ),
        context=AuthoredValue.unknown(note="not supplied"),
        constraints={
            "source_audio": AuthoredValue.declined(note="not to be changed")
        },
        authored_by="creator",
    )
    realisation = RealisationSpec(
        realisation_id="realisation-a",
        subject_ref="phrase-a",
        method=AuthoredValue.specified("FM synthesis"),
        provider=AuthoredValue.specified({"name": "builtin", "version": "1"}),
        parameters={"carrier_ratio": 1.5, "modulation_index": 2.0},
    )
    interpretation = InterpretationRecord(
        interpretation_id="interp-a",
        observation_ids=("obs-a",),
        statement=AuthoredValue.specified(
            "the pitch shift is audible, but the rhythm provides continuity"
        ),
        author_kind="human_reviewer",
        authored_by="reviewer-1",
        context=AuthoredValue.specified("studio headphones"),
        alternatives=("the repeated contour may be doing more identity work",),
        limitations=("not tested on speakers",),
    )

    proposal = CreativeProposalService().propose_phrase(
        score,
        "phrase-a",
        seed=75,
        operation="transposition",
        policy=ProposalPolicy(allowed_operations=("transposition",)),
        authored_intent=intent,
        realisation=realisation,
        observations=(observation,),
        interpretations=(interpretation,),
    )
    payload = proposal.to_dict()
    assert payload["authored_context"]["intent"]["context"]["state"] == "unknown"
    assert payload["authored_context"]["intent"]["constraints"]["source_audio"][
        "state"
    ] == "declined"
    assert payload["authored_context"]["realisation"]["method"]["value"] == (
        "FM synthesis"
    )
    assert payload["observations"][0]["findings"]["listener_note"].startswith(
        "contour remains"
    )
    assert payload["interpretations"][0]["observation_ids"] == ["obs-a"]
    assert payload["interpretations"][0]["author_kind"] == "human_reviewer"

    result = CreativeProposalService().apply(
        score,
        proposal,
        CreativeProposalService().decide(
            score,
            proposal,
            decision="approve",
            decided_at="2026-12-18T15:01:00Z",
            rationale="apply only the approved phrase transformation",
        ),
    )
    reopened_score = Score.from_dict(result.result_score.to_dict())
    assert reopened_score.to_dict() == result.result_score.to_dict()
    assert "m36_experiment_log" not in reopened_score.metadata
    saved = result.provenance["proposal"]
    assert saved["authored_context"] == payload["authored_context"]
    assert saved["observations"] == payload["observations"]
    assert saved["interpretations"] == payload["interpretations"]


def test_interpretation_cannot_reference_an_unattached_observation():
    from reawarp.composition.m36_proposals import (
        AuthoredValue,
        CreativeProposalService,
        InterpretationRecord,
    )

    score = _score()
    with pytest.raises(ValueError, match="missing observation"):
        CreativeProposalService().propose_phrase(
            score,
            "phrase-a",
            seed=76,
            operation="transposition",
            policy=ProposalPolicy(allowed_operations=("transposition",)),
            interpretations=(
                InterpretationRecord(
                    interpretation_id="orphan",
                    observation_ids=("not-attached",),
                    statement=AuthoredValue.specified("unsupported inference"),
                ),
            ),
        )


def test_proposal_decision_record_is_explicitly_named():
    from reawarp.composition.m36_proposals import DecisionRecord, ProposalDecision

    assert DecisionRecord is ProposalDecision


def test_authored_contract_records_round_trip_without_collapsing_states():
    from reawarp.composition.m36_proposals import (
        AuthoredIntent,
        AuthoredValue,
        IdentityDimension,
        IdentitySpec,
        InterpretationRecord,
        ObservationRecord,
        RealisationSpec,
    )

    intent = AuthoredIntent(
        intent_id="intent-roundtrip",
        work_ref="work-1",
        statement=AuthoredValue.declined(note="intentionally withheld"),
        context=AuthoredValue.unknown(),
        constraints={"ending": AuthoredValue.not_applicable()},
    )
    identity = IdentitySpec(
        identity_id="identity-roundtrip",
        subject_ref="motif-1",
        dimensions=(
            IdentityDimension(
                "rhythm",
                AuthoredValue.specified("offbeat accents"),
                permission="preserve",
            ),
            IdentityDimension(
                "spectral grain",
                AuthoredValue.unknown(),
                permission="unspecified",
            ),
        ),
    )
    realisation = RealisationSpec(
        realisation_id="realisation-roundtrip",
        subject_ref="motif-1",
        role="target",
        method=AuthoredValue.specified("granular resynthesis"),
        provider=AuthoredValue.declined(),
        parameters={"grain_ms": 35},
    )
    observation = ObservationRecord(
        observation_id="observation-roundtrip",
        subject_ref="motif-1",
        source_revision="score-revision-1",
        observation_kind="descriptor",
        method="reawarp.numpy/2",
        findings={"onset_density_per_second": 4.5},
        context=AuthoredValue.unknown(),
        uncertainty={"tempo_bpm": "ambiguous octave fold"},
        limitations=("short source fragment",),
    )
    interpretation = InterpretationRecord(
        interpretation_id="interpretation-roundtrip",
        observation_ids=("observation-roundtrip",),
        statement=AuthoredValue.specified("onset density is locally high"),
        author_kind="rule_provider",
        authored_by="reawarp-descriptor-review",
        context=AuthoredValue.specified({"span": "phrase-only"}),
        alternatives=("density may be caused by a short transient cluster",),
    )

    assert AuthoredIntent.from_dict(intent.to_dict()) == intent
    assert IdentitySpec.from_dict(identity.to_dict()) == identity
    assert RealisationSpec.from_dict(realisation.to_dict()) == realisation
    assert ObservationRecord.from_dict(observation.to_dict()) == observation
    assert InterpretationRecord.from_dict(interpretation.to_dict()) == interpretation


def test_proposal_score_fingerprint_ignores_only_volatile_render_metadata():
    from reawarp.composition.m36_proposals import score_fingerprint

    score = _score()
    with_render_metadata = replace(
        score,
        metadata={
            **score.metadata,
            "performance": {"last_progress": 0.85},
            "render_provenance": {"render_id": "temporary-render"},
        },
    )
    with_authored_change = replace(
        score,
        metadata={**score.metadata, "creator_note": "new intent"},
    )
    assert score_fingerprint(score) == score_fingerprint(with_render_metadata)
    assert score_fingerprint(score) != score_fingerprint(with_authored_change)


def test_proposal_decision_records_who_made_the_decision():
    score = _score()
    service = CreativeProposalService()
    proposal = service.propose_phrase(
        score,
        "phrase-a",
        seed=77,
        operation="transposition",
        policy=ProposalPolicy(allowed_operations=("transposition",)),
    )
    decision = service.decide(
        score,
        proposal,
        decision="approve",
        decided_at="2026-12-18T15:02:00Z",
        rationale="explicit creator approval",
        decided_by="creator",
    )
    assert decision.decided_by == "creator"
    assert decision.to_dict()["decided_by"] == "creator"


def test_realisation_role_is_validated_as_current_target_or_reference():
    from reawarp.composition.m36_proposals import AuthoredValue, RealisationSpec

    with pytest.raises(ValueError, match="current, target or reference"):
        RealisationSpec(
            realisation_id="invalid-role",
            subject_ref="motif-1",
            role="guess",
            method=AuthoredValue.specified("sample playback"),
        )
