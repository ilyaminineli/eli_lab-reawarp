# Musical Algorithm Audit — chemistry

**Audit baseline:** 8 December 2026  
**Repository:** ilyaminineli/eli_lab-reawarp  
**Branch:** chemistry  
**Audited head:** c043732818994e1347b64e264c31d7e7624766ea

## Executive finding

Reawarp already has a meaningful deterministic composition foundation. The principal opportunity is not to replace its generator with a new framework, but to add musical behaviours that the current code does not yet express: independent rational rhythmic cycles, deliberate phase relationships, anchor-aware rhythmic absence, finer-grained phrase transformation, and musical evolution that works across micro-, meso- and macro-timescales.

This audit distinguishes an existing feature from a missing behaviour. A concept appearing in a guide or a fixed pattern family is not evidence that it is implemented as a generative algorithm.

## Existing algorithm inventory

| Area                     | Existing implementation                                                                                 | Status      | Musical limitation / next question                                                                                               |
| ------------------------ | ------------------------------------------------------------------------------------------------------- | ----------- | -------------------------------------------------------------------------------------------------------------------------------- |
| Euclidean rhythm         | mathematics/rhythms.py: euclidean_rhythm, rotate_pattern                                                | Implemented | Useful for regular pulse distribution, but no native rational-cycle relationship or phase trajectory model                       |
| Pattern vocabulary       | composition/patterns.py: 19 fixed families                                                              | Implemented | Good source vocabulary; most patterns are 16-step collections, not a general rhythmic grammar                                    |
| Pattern relation         | relate_patterns: unison, interlock, shadow, call/response, counter-accent                               | Implemented | Relationships operate on one shared integer cycle length                                                                         |
| Phrase transformation    | evolve_phrase                                                                                           | Implemented | Existing retrograde, augmentation, diminution, fragment, reorder and displacement are useful but operate on a fixed integer grid |
| Section-aware drums      | generators/percussion.py: section plans, role families, linked kick/snare/hat patterns                  | Implemented | Cycle drift is integer-step and small; the shared bar grid remains dominant                                                      |
| Break mutation           | _mutate_break_bar, _build_break_events                                                                  | Implemented | Local, grid-preserving edits at cycle ends; no persistent generation tree or multi-scale break grammar at this layer             |
| Motif identity           | composition/motifs.py: extraction, identity dimensions and transformations                              | Implemented | Strong conceptual substrate; rhythmic identity needs additional descriptor and variation experiments                             |
| Phrase candidate lineage | composition/phrases.py: Score-native PhrasePlan, candidate batches, fingerprints, freeze/restore/branch | Implemented | Good candidate boundary; the current executable transformation set does not include polymetric overlay or ratchet grammar        |
| Structural memory        | composition/section_memory.py                                                                           | Implemented | Stores motif/role/activity/expectation information; future policies should query it rather than duplicate history                |
| Composition form         | composition/director.py, phrase.py, transitions.py, endings.py                                          | Implemented | Existing macro structure is not a substitute for a stateful performance decision policy                                          |
| Ambient bed              | synthesis/ambience.py                                                                                   | Implemented | Deterministic drone/noise bed with fades and stereo delays; not yet a source-derived evolving environment                        |
| Sound objects            | synthesis/sound_object.py, workshop.py                                                                  | Implemented | Schema v1, layered renderer and modal/additive helpers exist; M43 should extend these rather than create a second renderer       |
| Break audio processing   | transforms/analysis.py, effects.py, pipeline.py                                                         | Implemented | Nine low-level transforms already exist; new work should plan contextual recipes around them                                     |
| Deterministic randomness | core/random_streams.py                                                                                  | Implemented | Stable seed derivation exists; new experiments should derive streams down to voice/cycle/event scope                             |

## Missing or under-expressed behaviours

| Priority | Behaviour                                                                    | Classification                                                | Proposed research                                                          |
| -------- | ---------------------------------------------------------------------------- | ------------------------------------------------------------- | -------------------------------------------------------------------------- |
| P1       | Unequal rational cycles with exact beat positions                            | Missing in the runtime rhythm layer                           | CHEM-02: polymetric phase weave                                            |
| P1       | Phase drift as a phrase-level trajectory rather than a one-step bar rotation | Missing                                                       | Compare fixed phase, linear drift, and bounded return-to-phase             |
| P1       | Protected anchors plus deliberate omission in one coherent operation         | Partial                                                       | Combine anchor constraints, dropout and bounded ghost events               |
| P1       | Distinct event density, unpredictability and perceptual complexity           | Conceptual support exists; operational policy remains partial | Evaluate separately; never use event count as a proxy for complexity       |
| P2       | Multi-generation break evolution with identifiable parent/child regions      | Partial                                                       | CHEM-03: break genealogy and multi-scale mutation recipes                  |
| P2       | Rhythmic motif fingerprints and transformed recall                           | Partial                                                       | CHEM-04: compare timing/accent/IOI contours while tracking identity        |
| P2       | Source-derived ambient transformation as composition                         | Partial                                                       | CHEM-05: derive texture states from motifs/stems, not independent pads     |
| P2       | Hierarchical state choices across phrase and section boundaries              | Partial                                                       | CHEM-06/07: explicit policy experiments over existing memory and structure |
| P3       | Perceptual listening evidence attached to candidate comparison               | Partial                                                       | CHEM-08: matched-level, contextual, human review                           |

## Important implementation observations

1. MusicalEvent stores onset_beats and duration_beats as rational Beat values. This is the right substrate for polymeter; a new algorithm should not convert events to floating-point seconds for its authoritative timing.
2. Score enforces unique event IDs and sorts immutable event tuples. Research algorithms should return detached events or a detached Score, never edit the active project.
3. derive_seed already avoids process-randomized hash(). Stream names should be scoped to voice, cycle and operation so a new random draw in one lane cannot perturb another lane.
4. PhrasePlan and candidate fingerprints already provide a useful provenance boundary. Do not create a parallel candidate ID system.
5. SectionMemory already records motif recurrence, role usage, transformations, expectations and return opportunities. Future directors should query it instead of introducing a second long-term memory store.
6. The ambient path and Sound Object Workshop are distinct existing capabilities. Do not conflate a whole-field ambience render with a layered, reusable sound object.

## Test and validation baseline

The audited chemistry tree had no tracked tests/ directory at the baseline commit. pyproject.toml configures testpaths = ["tests"], and the 7 December strategic reassessment records that the configured CI jobs stopped at pytest collection because no tests were discovered.

This branch now establishes a focused tests/chemistry/ suite for the initial prototype. That is a branch-local research baseline; it does not repair the separate strategy/intelligent-creative-lab branch unless the maintainers deliberately port or merge tests there.

## What should not be duplicated

- Do not replace GenerationConfig, Score, PhrasePlan, SectionMemory, arrangement, endings or the existing renderer.
- Do not create another autonomous performance runner, archive/session model, Sound Object library or Qt workspace on this branch.
- Do not implement M43's production procedural-source registry here.
- Do not turn this research prototype into a second M44 candidate service.
- Do not introduce FluCoMa or a mandatory audio/ML dependency.

## Recommended next steps

1. Validate the rational polymetric phase-weave prototype with deterministic tests and listening examples.
2. Extend to phrase-aware rhythmic mutation: anchor-preserving fragmentation, controlled bursts, variable ratchets and omission schedules.
3. Add rhythmic identity descriptors that can distinguish recurrence from a merely similar event count.
4. Study source-derived ambient state changes using the existing source/object abstractions.
5. Build a compact improvisation policy experiment that consumes SectionMemory and emits inspectable decisions without orchestrating audio rendering.
6. Deliver integration contracts and matched listening evidence to the M43–M46 implementation branch.

## CHEM-03 implementation update — 8 December 2026

Added src/reawarp/composition/rupture_research.py as a separate research grammar. It composes burst, ratchet, omission and collapse gestures from detached MusicalEvent sequences. Recipes are serializable, source-fingerprinted and exact in beat time; protected anchors cannot be omitted or expanded. A focused test file covers deterministic output, stale-source rejection, lineage, exact offsets, residue preservation and event budgets.

This does not replace generators/percussion.py, the low-level audio transformation pipeline, or the production M44 candidate service. Imported-audio break genealogy and perceptual listening examples remain next-stage work.
