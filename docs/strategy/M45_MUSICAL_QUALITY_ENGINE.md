# M45-A1 — Autonomous Musical Development

**Status:** implementation in progress · 8 December 2026  
**Production target:** `strategy/intelligent-creative-lab`  
**Work branch:** `work/m45-musical-quality`

## Intent

Turn the existing M45 Performance runner and M46 Performance workspace into a usable autonomous composition instrument. A session must progress through a complete, detached project by making deterministic, profile-specific musical decisions and applying actual phrase changes to the canonical Score and rendered stems. It must not stop at proposing candidate cards.

## Existing state

- M28 already provides phrase identity, transformation candidates, freeze/branch lineage and source-score staleness checks.
- M30 provides bounded section memory, motif return opportunities and transformation history.
- M45 provides an auditable policy-provider boundary, a bounded runner, detached project execution, cancellation and checkpoints.
- M46 already mounts a Performance workspace and wires runner progress, resume and explicit promotion.
- The Performance page currently receives empty policy and operation registries from MainWindow. No built-in musical behaviour is registered, so Start is disabled in the production application.
- The renderer can render a modified Score with the current GenerationConfig. Event-backed stems can therefore be refreshed while specialist texture/ambience stems that have no Score voice remain unchanged.

## Goals

1. Register all eight supported profiles: CHAOTIC, ORGANIC, FRACTURED, HYPERACTIVE, HYPNOTIC, ASYMMETRIC, AMBIENT and HYBRID.
2. Make every profile select phrases and transformation families differently, using the brief, macros, position, recent decisions and SectionMemory. Policies remain pure and deterministic.
3. Execute a selected M28 phrase candidate against a detached project, freeze its ancestry, re-render the changed Score voices and preserve unrelated event and non-event stem material.
4. Rank candidates with a visible metric vector (identity retention, novelty, rhythmic variety, density fit and anchor continuity). Profile weights may differ; a single opaque global quality score is not acceptable.
5. Persist candidate IDs, selected candidate, quality diagnostics and recent operation history in the session record/checkpoint.
6. Wire default policies and operations into MainWindow so the existing Performance workspace can start a complete offline session.
7. Preserve explicit promotion: a from-material source is never changed by autonomous execution.

## Non-goals for M45-A1

- No live audio callback or real-time improvisation.
- No second phrase, timeline or candidate store.
- No automatic promotion into the active project.
- No rewriting or replacement of the existing generator.
- No arbitrary FX graph.
- No claim that symbolic metrics replace matched-level listening.

## Architecture

`PerformanceBrief + PerformanceState + PerformanceSnapshot` are consumed by pure built-in policy providers. The selected provider creates a validated `PerformanceActionProposal` targeting the next eligible M28 phrase. A registered `develop_phrase@1` operation generates an offline candidate batch, measures its candidate metrics, selects using the profile's transparent preference weights, freezes the chosen candidate through M28, and re-renders the resulting Score with the current project config.

The operation returns the updated detached project, exact rational phrase-end position, candidate lineage and quality diagnostics. The runner commits only after existing cancellation, fingerprint, frame-count and sample-rate checks succeed.

The Performance snapshot exposes bounded phrase summaries (identity, bounds, section, motif IDs, event count and roles) through its diagnostics. Existing SectionMemory remains the sole canonical memory store; no parallel memory database is introduced.

## Profile behaviour contract

| Profile     | Transformation tendency                                             | Selection preference                                  |
| ----------- | ------------------------------------------------------------------- | ----------------------------------------------------- |
| CHAOTIC     | inversion, retrograde, fragmentation, displacement                  | novelty and rhythmic variety                          |
| ORGANIC     | transposition, augmentation, extension, displacement                | identity, continuity and controlled novelty           |
| FRACTURED   | fragmentation, truncation, displacement                             | rupture and contrast while retaining boundary anchors |
| HYPERACTIVE | diminution, extension, displacement, transposition                  | activity, density fit and rhythmic variety            |
| HYPNOTIC    | augmentation, diminution, displacement, no-change                   | motif identity, recurrence and stable anchors         |
| ASYMMETRIC  | displacement, retrograde, augmentation, diminution                  | rhythmic variety and controlled identity shifts       |
| AMBIENT     | augmentation, fragmentation, truncation, no-change                  | spacious density, continuity and boundary stability   |
| HYBRID      | inversion, augmentation, fragmentation, displacement, transposition | balanced multi-objective selection                    |

Macro values (CHAOS, DENSITY, MUTATION and SPACE) tune each profile's bounded candidate budget and preference weights; they do not replace the profile's decision policy.

## Determinism and safety

- Use `derive_seed` namespaced by performance, profile, decision index and phrase ID.
- Keep exact `Fraction` beat positions in every policy and execution result.
- Candidate creation and rendering occur on the runner's detached clone, never the caller's source project.
- Respect frozen phrases, pinned motif identity, locked roles, decision/section/time limits and cancellation.
- Reject stale source fingerprints, out-of-phrase events, non-finite render buffers and misaligned stems.
- Record the selected candidate and metric vector in the decision/session provenance.

## Acceptance

- All eight profiles register and are individually available in MainWindow.
- Same brief, state, snapshot and seed produce the same proposal and selected candidate.
- Profiles produce observably different operation/weight policies for the same input.
- Candidate evaluation is deterministic, finite and exposes all component metrics.
- The selected candidate changes the intended phrase only; unrelated Score events remain byte-equivalent.
- Rerendered event-backed stems are finite and frame-aligned; unrelated specialist stems remain intact.
- Candidate lineage and quality diagnostics survive checkpoint save/load.
- Frozen phrases, pinned identities, locked roles, stale fingerprints, cancellation and missing providers fail safely.
- The complete existing test suite and desktop smoke workflow pass on the configured Python matrix.
- Human listening remains a separate acceptance gate for musical quality.

## Follow-on musical-quality work

Cross-family break reassembly is a separate M44-quality extension because the current break-genealogy contract is single-source. It needs a true multi-source lineage model (source IDs, family labels, source hashes, per-source fragment offsets and cross-source transition records) before it can be safely exposed to autonomous performance. It will build on this M45-A1 operation/runtime contract rather than being simulated by concatenating unrelated samples and losing provenance.
