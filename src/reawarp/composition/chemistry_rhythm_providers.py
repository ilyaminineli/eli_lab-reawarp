"""Detached adapters from chemistry research algorithms to the M44 provider contract."""
from __future__ import annotations
from dataclasses import replace
from fractions import Fraction
from typing import Any, Mapping
from reawarp.composition.phrases import PhrasePlan
from reawarp.composition.rhythm_research import ALGORITHM_ID as WEAVE_ID, ALGORITHM_VERSION as WEAVE_VERSION, PolymetricLayer, build_polymetric_weave
from reawarp.composition.rupture_research import RUPTURE_ALGORITHM_ID, RUPTURE_ALGORITHM_VERSION, compose_rhythmic_rupture
from reawarp.score.model import Score


def _cancel(event: Any | None, stage: str) -> None:
    if event is not None and event.is_set():
        raise RuntimeError(
            f"chemistry rhythm mutation cancelled during {stage}")


def _scope(score: Score, spec: Any):
    plan = PhrasePlan.from_score(score)
    phrase = next(
        (p for p in plan.phrases if p.phrase_id == spec.phrase_id), None)
    if phrase is None:
        raise KeyError(f"unknown rhythm mutation phrase: {spec.phrase_id}")
    roles = set(spec.target_roles)
    if not roles.issubset(set(phrase.roles)):
        raise ValueError("provider target roles must belong to target phrase")
    if roles.intersection(set(spec.locked_roles)):
        raise ValueError("provider cannot mutate a locked role")
    if spec.phrase_id in set(spec.frozen_phrase_ids):
        raise ValueError("provider cannot mutate a frozen phrase")
    by_id = {e.event_id: e for e in score.events}
    in_scope = {
        eid for eid in phrase.event_ids
        if eid in by_id and by_id[eid].voice_id in roles
    }
    if not in_scope:
        raise ValueError("target phrase has no events in selected roles")
    protected = set(spec.protected_event_ids)
    unknown_protected = protected - in_scope
    if unknown_protected:
        raise ValueError(
            "protected event IDs must belong to the target phrase/roles: "
            + ", ".join(sorted(unknown_protected))
        )
    selected = in_scope - protected
    if not selected:
        raise ValueError(
            "target phrase has no mutable events after protected anchors")
    return phrase, selected, in_scope


def _validated_score(source: Score, events: tuple, phrase: Any, selected: set[str], roles: set[str], budget: int) -> Score:
    if len(events) > budget:
        raise ValueError("chemistry provider exceeded M44 event budget")
    original = {e.event_id: e for e in source.events}
    output = {e.event_id: e for e in events}
    if len(output) != len(events):
        raise ValueError("chemistry provider generated duplicate event IDs")
    for eid, event in original.items():
        if eid not in selected and (eid not in output or output[eid].to_dict() != event.to_dict()):
            raise ValueError(
                f"chemistry provider changed event {eid!r} outside target phrase/role")
    for eid, event in output.items():
        prior = original.get(eid)
        if prior is not None and prior.to_dict() == event.to_dict():
            continue
        if event.voice_id not in roles:
            raise ValueError(
                "chemistry provider changed an event outside target roles")
        if event.onset_beats < phrase.start_beats or event.end_beats > phrase.end_beats:
            raise ValueError(
                "chemistry provider event falls outside target phrase")
        if not isinstance(event.onset_beats, Fraction) or not isinstance(event.duration_beats, Fraction):
            raise ValueError(
                "chemistry provider must retain exact rational timing")
    return replace(source, events=tuple(events))


class PolymetricPhaseWeaveProvider:
    algorithm_id = WEAVE_ID
    algorithm_version = str(WEAVE_VERSION)

    def mutate(self, score: Score, spec: Any, cancel_event: Any | None = None) -> Score:
        _cancel(cancel_event, "start")
        phrase, selected, _in_scope = _scope(score, spec)
        params: Mapping[str, Any] = spec.parameters
        raw = params.get("layers")
        if not isinstance(raw, (list, tuple)) or not raw:
            raise ValueError("polymetric provider requires parameters.layers")
        layers = tuple(PolymetricLayer(**dict(item)) for item in raw)
        roles = set(spec.target_roles)
        if {layer.voice_id for layer in layers} != roles:
            raise ValueError(
                "polymetric layers must exactly match target_roles")
        weave = build_polymetric_weave(phrase.start_beats, phrase.end_beats, layers,
                                       seed=spec.seed, max_events=min(int(spec.max_event_count), 100_000))
        _cancel(cancel_event, "generation")
        retained = tuple(e for e in score.events if e.event_id not in selected)
        return _validated_score(score, retained + weave.events, phrase, selected, roles, spec.max_event_count)


class RhythmicRuptureProvider:
    algorithm_id = RUPTURE_ALGORITHM_ID
    algorithm_version = str(RUPTURE_ALGORITHM_VERSION)

    def mutate(self, score: Score, spec: Any, cancel_event: Any | None = None) -> Score:
        _cancel(cancel_event, "start")
        phrase, selected, in_scope = _scope(score, spec)
        params: Mapping[str, Any] = spec.parameters
        # Include protected anchors as context for the rupture grammar, while
        # keeping them outside the mutable set enforced by _validated_score.
        source = tuple(e for e in score.events if e.event_id in in_scope)
        result = compose_rhythmic_rupture(
            source,
            phrase.start_beats,
            phrase.end_beats,
            profile=str(params.get("profile", "")),
            seed=spec.seed,
            protected_event_ids=tuple(spec.protected_event_ids),
            max_generated_events=min(
                int(params.get("max_generated_events", 32)),
                128,
                int(spec.max_event_count),
            ),
        )
        _cancel(cancel_event, "generation")
        retained = tuple(e for e in score.events if e.event_id not in in_scope)
        return _validated_score(
            score, retained + result.events, phrase, selected,
            set(spec.target_roles), spec.max_event_count,
        )


def register_chemistry_rhythm_providers(registry: Any) -> Any:
    registry.register(PolymetricPhaseWeaveProvider())
    registry.register(RhythmicRuptureProvider())
    return registry
