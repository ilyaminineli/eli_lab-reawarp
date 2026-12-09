# CHEM-02 — Advanced Rhythmic Systems

## 1. Research question

How can Reawarp create interlocking, shifting rhythmic layers that remain compositionally legible without forcing every role onto the same 16-step bar grid?

The current implementation already provides Euclidean rhythms, named 16-step families, linked kick/snare/hat relationships, section-aware pattern changes and small bar-level break mutations. The missing capability is a general, Score-native representation of independent rational cycle lengths and evolving phase relationships.

## 2. Prototype: Rational Polymetric Phase Weave

**Module:** src/reawarp/composition/rhythm_research.py  
**Status:** research prototype; not the public M44 service  
**Dependencies:** existing NumPy and Reawarp modules only

Each voice is described by:

- cycle_beats: exact rational duration of one cycle;
- steps_per_cycle and pulses: Euclidean pulse distribution;
- phase_beats: initial phase offset;
- phase_drift_per_cycle: rational phase change after each cycle;
- rotation: rotation of the Euclidean pattern;
- accent_step_indices: grid cells that receive an accent boost;
- protected_step_indices: active hits that cannot be removed by dropout;
- dropout_probability: chance of omitting an unprotected pulse;
- ghost_probability and max_ghosts_per_cycle: bounded rest-cell ornament generation;
- velocity_jitter: bounded, reproducible per-cell variation.

The result contains detached MusicalEvent(kind="hit") objects. Event positions and durations stay as Fraction beat values. Each voice/cycle/step has an independently derived random stream; adding a hat layer cannot perturb kick decisions.

### Phase model

For a layer with cycle length C, initial phase φ₀, drift δ, cycle index n, and grid step k among S steps:

φₙ = (φ₀ + nδ) mod C

tₙ,ₖ = t₀ + nC + (φₙ + kC/S) mod C

Only indices selected by the Euclidean pulse pattern become core hits. A pulse may be omitted by dropout unless it is protected. Rest cells may become ghosts, but the number of ghosts per cycle is capped.

This is a phase trajectory, not a tempo change. The Score tempo map and meter remain untouched.

### Exact alignment period

Phase drift extends the recurrence period. For layer i, let Cᵢ be its rational cycle length and δᵢ its rational per-cycle phase drift. The smallest positive number of cycles that restores the initial phase is:

Nᵢ = denominator(δᵢ / Cᵢ)

When δᵢ is zero, Nᵢ is one. The effective recurrence length for that layer is Pᵢ = Nᵢ Cᵢ. Reduce each Pᵢ to aᵢ/bᵢ; the complete pattern recurrence is:

T = lcm(a₁, ..., aₘ) / gcd(b₁, ..., bₘ)

This is exact for the rational cycle and phase model. It is a structural recurrence descriptor, not a requirement that a composition run until full alignment occurs.

## 3. Reproducible example

Use a 32-beat window with three voices:

| Voice |     Cycle | Grid | Pulses | Phase |         Drift |
| ----- | --------: | ---: | -----: | ----: | ------------: |
| Kick  |   4 beats |   16 |      4 |     0 |             0 |
| Snare |   5 beats |   10 |      3 |   1/4 | 1/8 per cycle |
| Hat   | 7/2 beats |   14 |      7 |     0 |             0 |

The raw cycle lengths align every 140 beats, but that is not yet a full pattern recurrence: the snare phase has advanced through 28 drift increments and has not returned to its starting phase. It takes 40 snare cycles for the additional 1/8-beat drift to return to a whole-cycle offset. The full three-layer pattern therefore recurs after 1,400 beats, well beyond the 32-beat excerpt. The excerpt nevertheless has a stable four-beat kick reference, a five-beat snare cycle that gradually shifts, and a faster seven-pulse upper layer.

With no dropout or ghosts, the excerpt yields 32 kick, 19 snare and 64 hat events. The numbers describe event activity only; they are not a measure of musical complexity or quality.

Example construction:

```python
from fractions import Fraction

from reawarp.composition.rhythm_research import (
    PolymetricLayer,
    build_polymetric_weave,
)

layers = (
    PolymetricLayer(
        voice_id="kick",
        cycle_beats=4,
        steps_per_cycle=16,
        pulses=4,
        accent_step_indices=(0, 8),
        protected_step_indices=(0, 8),
    ),
    PolymetricLayer(
        voice_id="snare",
        cycle_beats=5,
        steps_per_cycle=10,
        pulses=3,
        phase_beats=Fraction(1, 4),
        phase_drift_per_cycle=Fraction(1, 8),
    ),
    PolymetricLayer(
        voice_id="hat",
        cycle_beats=Fraction(7, 2),
        steps_per_cycle=14,
        pulses=7,
    ),
)

result = build_polymetric_weave(0, 32, layers, seed=4312)
print(result.alignment_period_beats)  # 1400
print(result.event_count)             # 115
```

## 4. What this algorithm solves

- Unequal cycles are first-class parameters rather than separate hand-authored patterns.
- Phase drift can be gradual and reproducible without changing tempo or meter.
- Stable anchors can coexist with local omissions and ghost events.
- Exact Score timing is retained.
- Random decisions are isolated by voice/cycle/cell.
- Event budgets and cycle limits are checked before generation.

## 5. Failure conditions and limitations

1. **No perceptual anchor:** if every layer has unrelated cycles and timbres, the weave may lose a central reference. Use one stable or slowly changing role as an orientation layer.
2. **Excessive alignment period:** a large common period can make a pattern feel unbounded. A listener may not need the mathematical full cycle; phrase-level returns or deliberate cuts can provide local closure.
3. **Phase drift becomes a blur:** fast drift can obscure the underlying motif. Keep drift small relative to the cycle and evaluate at phrase boundaries.
4. **Ghosts become clutter:** a high ghost probability is not automatically useful. Keep a low cap and use ghosts as punctuation.
5. **Euclidean regularity remains audible:** the prototype distributes pulses evenly. Breakcore bursts, irregular gaps and transient-level micro-fragmentation need separate grammars.
6. **No automatic listening judgement:** diagnostics report counts and exact alignment, not groove or artistic quality.

## 6. Evaluation protocol

Compare these variants using the same source material, tempo, sound palette and playback level:

- A: existing 16-step role patterns.
- B: unequal cycles with static phase.
- C: unequal cycles with slow phase drift.
- D: C plus protected anchors and sparse dropout.
- E: D plus a bounded number of ghost events.

Inspect:

- events per role and inter-onset interval distribution;
- recurrence and alignment period;
- phase offset by cycle;
- anchor preservation and dropout count;
- changes to unrelated event streams under seed perturbation.

Listening review:

- Can the listener identify an anchor?
- Does the shift create tension or merely sound late?
- Do the layers form an interlock rather than unrelated activity?
- Does negative space feel intentional?
- Does the rhythm still have a phrase identity after several cycles?

Use matched-context listening sets. Do not select a winner from a single entropy, density or similarity number.

## 7. Production integration contract

The prototype is intentionally not RhythmMutationEngine and does not generate candidates, freeze phrases, or write projects. Its adoption boundary is:

- **Input:** immutable rational beat window, immutable layer specifications and a root seed.
- **Output:** detached MusicalEvent tuple, exact alignment period and per-layer diagnostics.
- **State:** none; the function is pure with respect to caller-owned objects.
- **Determinism:** same inputs, seed, NumPy environment and algorithm version yield the same output.
- **Timing:** Fraction beat values; no floating-point seconds are authoritative.
- **Mutation:** no source Score or asset is modified.
- **Budget:** maximum layers, cycles and event count are validated.
- **Dependency:** existing NumPy, derive_seed, euclidean_rhythm and MusicalEvent.

The M44 implementation branch should decide whether to adapt this algorithm into its canonical Score-candidate pipeline. It should retain its own mutation spec, protected-event checks, source fingerprint validation, candidate lineage and human review workflow.

## 8. Next research extensions

1. Burst grammar with variable-length clusters and deliberately designed gaps.
2. Accent-only transformations that preserve onset positions.
3. Phrase-level omission schedules that become recurring rhythmic signatures.
4. Motif-conditioned polymetric recall: reintroduce a previous cycle with changed phase but preserved anchor accents.
5. Break-derived micro-fragments that are triggered by the symbolic rhythm layer.
