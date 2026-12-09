# REAWARP / 再変形 — Algorithmic Research Overview

**Workstream:** chemistry  
**Baseline:** 8 December 2026  
**Parallel implementation branch:** strategy/intelligent-creative-lab

## Mission

Develop Reawarp's musical decision-making and compositional algorithms without duplicating the production architecture being implemented in the parallel branch. The central design rule is **controlled unpredictability, not arbitrary randomness**.

The goal is not maximal note count, density, or mathematical novelty. An algorithm is valuable only when it contributes an audible musical relationship: identity, tension, contrast, recurrence, surprise, space or development.

## Workstream boundary

| chemistry owns                                             | strategy/intelligent-creative-lab owns                       |
| ---------------------------------------------------------- | ------------------------------------------------------------ |
| Musical algorithm research and prototypes                  | M43–M46 production services                                  |
| Rhythm grammars, polyrhythm and break behaviour            | Procedural-source registry and sound-object schema migration |
| Motif identity and phrase-development policies             | Production Score rhythm mutation service integration         |
| Ambient composition logic and transformation recipes       | Autonomous Performance runner, archive and worker lifecycle  |
| Behaviour profiles and decision policies                   | Qt Performance workspace                                     |
| Reproducible experiments, listening protocols and evidence | Production acceptance, packaging and UI integration          |

Prototype code must be clearly identified as research. It may use Reawarp's actual MusicalEvent, Score, PhrasePlan, SectionMemory, random streams and DSP helpers, but it must not become a parallel renderer, project model or service framework.

## Prioritized work packages

| Priority | Package                                 | First deliverable                                       | Gate                                                                        |
| -------- | --------------------------------------- | ------------------------------------------------------- | --------------------------------------------------------------------------- |
| P0       | CHEM-01 — Existing Algorithm Audit      | This audit and a tracked test baseline                  | Existing features and gaps are distinguished accurately                     |
| P1       | CHEM-02 — Advanced Rhythmic Systems     | Rational polymetric phase weave                         | Exact beat timing, deterministic independent lanes, bounded events          |
| P1       | CHEM-03 — IDM / Breakcore Composition   | Multi-scale burst, omission and break evolution recipes | Musical contrast is not reduced to speed or event count                     |
| P2       | CHEM-04 — Motif and Phrase Intelligence | Rhythmic motif descriptors and transformed recall tests | Transformed material remains recognisable for stated reasons                |
| P2       | CHEM-05 — Ambient Environments          | Source-derived ambient evolution recipes                | Texture is connected to musical source identity                             |
| P2       | CHEM-06 — Generative Models             | Hierarchical rule/transition experiments                | Every method solves a named compositional problem                           |
| P2       | CHEM-07 — Improvisational Behaviour     | Profile policy and inspectable decision prototype       | State and memory alter decisions coherently                                 |
| P1       | CHEM-08 — Evaluation                    | Deterministic statistics plus matched listening sets    | No universal scalar artistic score                                          |
| P2       | CHEM-09 — Integration                   | M43–M46 contracts and adoption notes                    | Parallel branch can adopt validated ideas without architectural duplication |

## Research quality rules

Every experiment must record:

- Musical question and intended perceptual effect.
- Inputs, outputs, algorithm version and bounded parameter ranges.
- Root seed and named independent seed streams.
- Exact timing model and source fingerprints when applicable.
- A baseline to compare against.
- Structural and statistical observations.
- Human listening notes and candidate identifiers.
- Known failure conditions and integration status.

Statistical measures may explain a candidate; they do not establish that it is artistically successful. Listening review must ask whether the groove, identity, surprise, tension, spacing and progression are useful in context.

## First concrete research slice

The rhythm_research.py module implements a detached rational polymetric weave. It combines Euclidean pulse distributions with independent rational cycle lengths, per-cycle phase drift, protected anchors, bounded dropout/ghost events and independent deterministic streams down to each voice/cycle/cell.

The prototype returns MusicalEvent values and diagnostics. It does not mutate a Score or own candidate lifecycle. The production M44 branch may adopt the algorithm or adapt its contract into the canonical mutation service after review.

## CHEM-03 progress — IDM / Breakcore rupture grammar

The first CHEM-03 prototype is in src/reawarp/composition/rupture_research.py. It adds four source-bound, serializable phrase gestures: shatter, burst_gap, stutter_return, and collapse. These are symbolic Score-event transformations with exact rational timing, protected anchors, deterministic child-event lineage, stale-source checks and generated-event budgets.

The prototype intentionally changes timing, phrase grouping and silence before increasing event count. It does not yet rewrite audio buffers or claim perceptual success; matched-context rendering and listening remain required.

## CHEM-03 extension — Source-break genealogy

The symbolic rupture grammar is now complemented by `src/reawarp/composition/break_genealogy.py`. The audio research layer uses the existing transient slicer to build source-frame regions, stable parent/child fragment IDs, basic transient descriptors and a source-audio fingerprint. Reassembly recipes support `cutup`, `fracture`, `stutter_return` and `reverse_call`, then render from those actual source regions while returning an output-to-source lineage map.

This is a detached NumPy research prototype. It does not replace the production audio pipeline, own a source registry, or duplicate M44 candidate lifecycle. Structural tests cover frame boundaries, deterministic recipes, source immutability, recursive ancestry, stale-source rejection and mono/stereo handling. Perceptual success remains unverified until matched listening examples are rendered and reviewed. See [BREAK_GENEALOGY_AND_REASSEMBLY.md](BREAK_GENEALOGY_AND_REASSEMBLY.md).

## CHEM-03 listening evidence workflow

The source-break listening laboratory is implemented as `reawarp-break-lab`. It exports a common-level source reference and the four source-bound fragment reassemblies, plus an offline waveform/lineage report and an evaluation form that exports human listening notes. The experiment manifest records active-RMS matching, peak limits, source fingerprint, deterministic seeds and exact frame maps. This prepares the listening study; it does not claim any gesture has won perceptually. See [SOURCE_BREAK_LISTENING_LAB.md](SOURCE_BREAK_LISTENING_LAB.md).

## CHEM-03 desktop listening interface

The existing source-break listening service is now exposed inside the Qt application as a dedicated **Break Listening Lab** workspace under COMPOSE. It calls `run_source_break_listening_lab` in the existing render worker and presents the source reference alongside `cutup`, `fracture`, `stutter_return` and `reverse_call`.

The workspace exposes the service's transient threshold, minimum spacing, fragment budget, rupture gap, stutter count, active-frame gate, makeup-gain cap and peak ceiling. It previews the selected render through the shared audio player and waveform/spectrogram widget, marks fragment placements, displays source/output frame lineage and fragment descriptors, and saves human listening ratings/notes next to the render manifest.

This is a listening and inspection surface, not an automatic artistic selector. It reuses the existing renderer, matching, manifest and lineage contracts; no second DSP implementation or persistent project format was added. See [BREAK_LISTENING_UI.md](BREAK_LISTENING_UI.md).

## CHEM-02 / CHEM-03 desktop Rhythm & Rupture workspace

The existing `PolymetricLayer` / `build_polymetric_weave` and `compose_rhythmic_rupture` research APIs are now exposed in the Qt application under **COMPOSE → Rhythm & Rupture**.

The Polymetric Phase Weave tab edits each layer's rational cycle, steps, pulse count, phase, phase drift, dropout probability, ghost probability and per-cycle ghost cap. Its baseline uses the same layer definitions and seed but disables phase drift, dropout and ghosts. The transformed comparison therefore isolates those evolving behaviours while retaining the original cycle and pulse structure. Per-layer cycle, hit, drop and ghost diagnostics are shown.

The Rupture Grammar tab exposes `shatter`, `burst_gap`, `stutter_return` and `collapse`, together with the root seed, rational beat window, additional protected event IDs and generated-event budget. Its source can be the built-in reference groove, the latest phase-weave output, or the currently loaded project Score. All transformations remain detached and recipe-bound; project Score data is not changed.

Both tabs render before/after event windows through the existing `ScoreRenderer`, use the same tempo map and sample rate within each pair, and apply one shared peak-safety gain. The workspace does not independently loudness-normalize the two versions. The reference audition uses the renderer's deterministic reference voice path; it is a controlled algorithm preview rather than a substitute for the full sample-bank production render. Waveform and spectrogram views use the shared `AudioPreview` widget.

The UI exposes research outputs for inspection and listening only. It does not create a second Score model, candidate lifecycle, project format or production mutation service. See [RHYTHM_RUPTURE_UI.md](RHYTHM_RUPTURE_UI.md).
