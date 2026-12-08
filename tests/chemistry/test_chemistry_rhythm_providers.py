"""Contract tests for detached chemistry-to-M44 adapters."""
from fractions import Fraction
from types import SimpleNamespace
import pytest
from reawarp.composition.chemistry_rhythm_providers import PolymetricPhaseWeaveProvider, RhythmicRuptureProvider
from reawarp.composition.phrases import PhrasePlan, PhraseSpan
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score

def _score():
    events = (
        MusicalEvent("kick-a","kick",Fraction(0),Fraction(1,8),kind="hit"),
        MusicalEvent("kick-b","kick",Fraction(2),Fraction(1,8),kind="hit"),
        MusicalEvent("snare-a","snare",Fraction(1),Fraction(1,8),kind="hit"),
        MusicalEvent("lead-a","lead",Fraction(0),Fraction(1,4),kind="note",pitch=60),
    )
    plan = PhrasePlan((
        PhraseSpan("phrase-a",Fraction(0),Fraction(4),"presentation",roles=("kick","snare","lead"),event_ids=tuple(e.event_id for e in events)),
        PhraseSpan("phrase-b",Fraction(4),Fraction(8),"continuation",roles=("kick","snare","lead")),
    ))
    return plan.attach_to_score(Score(title="M44 adapter fixture",events=events))

def _spec(algorithm, parameters, **changes):
    values = dict(algorithm_id=algorithm,algorithm_version="1",phrase_id="phrase-a",target_roles=("kick","snare") if algorithm=="polymetric_phase_weave" else ("kick",),seed=90210,protected_event_ids=(),locked_roles=(),frozen_phrase_ids=(),max_event_count=128,parameters=parameters)
    values.update(changes)
    return SimpleNamespace(**values)

def test_polymetric_provider_is_deterministic_detached_and_phrase_scoped():
    source=_score(); before=source.to_dict()
    spec=_spec("polymetric_phase_weave",{"layers":[
        {"voice_id":"kick","cycle_beats":"4","steps_per_cycle":16,"pulses":4,"protected_step_indices":[0,8]},
        {"voice_id":"snare","cycle_beats":"5","steps_per_cycle":10,"pulses":3,"phase_beats":"1/4"},
    ]})
    provider=PolymetricPhaseWeaveProvider()
    first=provider.mutate(source,spec); second=provider.mutate(source,spec)
    assert first is not source and first.to_dict()==second.to_dict()
    assert source.to_dict()==before
    assert any(e.event_id.startswith("chem-poly-") for e in first.events)
    assert next(e for e in first.events if e.event_id=="lead-a").to_dict()==next(e for e in source.events if e.event_id=="lead-a").to_dict()

def test_rupture_provider_is_deterministic_and_preserves_unselected_roles():
    source=_score()
    spec=_spec("rhythmic_rupture_grammar",{"profile":"stutter_return","max_generated_events":16})
    provider=RhythmicRuptureProvider()
    first=provider.mutate(source,spec); second=provider.mutate(source,spec)
    assert first.to_dict()==second.to_dict()
    assert any("rupture" in e.tags for e in first.events)
    assert {e.event_id for e in first.events if e.voice_id=="snare"}=={"snare-a"}
    assert {e.event_id for e in first.events if e.voice_id=="lead"}=={"lead-a"}

def test_provider_rejects_locked_frozen_and_role_mismatch():
    source=_score(); provider=PolymetricPhaseWeaveProvider()
    spec=_spec("polymetric_phase_weave",{"layers":[
        {"voice_id":"kick","cycle_beats":4,"steps_per_cycle":8,"pulses":2},
        {"voice_id":"snare","cycle_beats":4,"steps_per_cycle":8,"pulses":2},
    ]})
    with pytest.raises(ValueError,match="locked"):
        provider.mutate(source,_spec("polymetric_phase_weave",spec.parameters,locked_roles=("kick",)))
    with pytest.raises(ValueError,match="frozen"):
        provider.mutate(source,_spec("polymetric_phase_weave",spec.parameters,frozen_phrase_ids=("phrase-a",)))
    with pytest.raises(ValueError,match="exactly match"):
        provider.mutate(source,_spec("polymetric_phase_weave",spec.parameters,target_roles=("kick",)))

def test_provider_honours_cancellation():
    class Cancelled:
        def is_set(self): return True
    spec=_spec("polymetric_phase_weave",{"layers":[
        {"voice_id":"kick","cycle_beats":4,"steps_per_cycle":8,"pulses":2},
        {"voice_id":"snare","cycle_beats":4,"steps_per_cycle":8,"pulses":2},
    ]})
    with pytest.raises(RuntimeError,match="cancelled"):
        PolymetricPhaseWeaveProvider().mutate(_score(),spec,Cancelled())
