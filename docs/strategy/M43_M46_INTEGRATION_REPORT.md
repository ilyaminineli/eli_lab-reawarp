# M43–M46 Autonomous Performance Machine — Integration Status

**Repository:** ilyaminineli/eli_lab-reawarp  
**Production branch:** strategy/intelligent-creative-lab  
**Chemistry branch:** chemistry (read-only dependency for this work)  
**Status date:** 8 December 2026  
**Status:** M44 chemistry integration validated on the disposable `integration/chemistry-m44-preview` branch. This is not merged back into `strategy/intelligent-creative-lab` or `main`.

## Executive status

The strategy branch supplies the M43–M46 production foundation. The disposable preview now overlays the chemistry research pages and M44 provider adapters, registers the polymetric weave, rhythmic rupture and break-genealogy providers in the actual MainWindow M44 registries, and routes validated outputs into existing M28 PhraseCandidate and M23 VariationCandidate lifecycles. The preview has been validated by a four-job CI run (Python 3.10, 3.11, 3.12 and Windows), with 185 regression tests passing on each runtime and the 13-workspace desktop smoke check passing.

The separation is deliberate. CHEM-02/03 music algorithms now have M44 adapters in the preview, but the eight autonomous behaviour profiles still belong to CHEM-07, which remains future work. No fake/default profile policy is installed and the Performance Start control remains disabled until a compatible policy provider and at least one real production execution operation are available.

## Branch ownership and research dependency

The chemistry head inspected for this report is 3f0a133486011c2e94e09fe92ee11db2226bd636. Its live research overview covers the rational polymetric weave, symbolic rupture gestures, source-break genealogy and listening workspaces. It also defines an explicit research gesture import flow into an editable M28 phrase: Replace or Add-as-layer, exact rational mapping, deterministic imported event IDs, M33 arrangement synchronisation, undo/redo, Gesture Archive/replay, and human Keep/Reject/Revise/Defer notes.

Chemistry's PRODUCTION_GESTURE_INTEGRATION.md explicitly says the archive/replay path remains a research-side prototype and does not introduce a second production candidate database or mutation service. CHEM-07 — Improvisational Behaviour — is still listed as future work. No production-compatible eight-profile policy provider is available at this inspected head.

Production adoption should therefore be an explicit adapter into Reawarp's canonical Score, M28 PhrasePlan, M33 Arrangement, candidate/variation lifecycle, Project archive and workers. The chemistry Qt research workspaces should not be copied into the strategy branch's production shell.

## Implemented foundations

| Milestone                                           | Production pieces now present                                                                                                                                                                                                                                                                                                                                                                                                                   | Status / remaining work                                                                                                                                                                                                                            |
| --------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| M43 — Procedural Sound Objects & Sonic Environments | Explicit NumPy provider registry for noise, impulse and modal sources; aliases for existing M31 model names; JSON recipe parameters; schema v1→v2 migration; deterministic bounded rendering, cancellation and finite/shape checks; Workshop registry resolution with visible unknown-provider errors.                                                                                                                                          | Foundation only. Granular, sample-derived, evolving ambience/environment providers; rich Workshop recipe controls; FDN integration recipes; 5/30s benchmarks and listening comparisons remain.                                                     |
| M44 — Rhythmic Mutation & Break Evolution           | Preview registers `polymetric_phase_weave@1`, `rhythmic_rupture_grammar@1` and `break_fragment_genealogy@1` in the real M44 registries. Score outputs are validated and wrapped as M28 phrase candidates; audio outputs retain placement IDs/ancestry and source/output hashes, then become M23 stem variation candidates. Stale-region rejection, frozen phrase/anchor protection, whole-phrase membership and source immutability are tested. | Integration is only on the disposable preview. PR #34 still has the MainWindow conflict. Human listening acceptance, target Windows algorithm benchmarks (4/8/16 bars and 5–15s breaks), and merging the resolved shell back into strategy remain. |
| M45 — Autonomous Performance Engine                 | Versioned PerformanceBrief, PerformanceState, PerformanceDecision, PerformanceRecord; eight profile identifiers; provider registry; deterministic director; stale revision/fingerprint and lock/freeze/pinned-motif validation; detached runner; operation allow-list; from-scratch/from-material source isolation; cancellation; atomic integrity-checked checkpoint/reopen and resume.                                                        | CHEM-07 profile policies and real M43/M44 operation providers are not yet registered. No autonomous session should start without them. Needs full replay/checkpoint/cancellation stress, 30s/180s resource benchmarks and listening.               |
| M46 — Autonomous Performance Workspace              | Eleventh Qt workspace integrated into existing MainWindow and cancellable worker system; session setup, macro controls, role locks, motif pins, phrase freezes, provider availability, status, decision history, checkpoint browse/resume, cancel and explicit output promotion.                                                                                                                                                                | Typed mid-session intervention queue (force mutation/transition, return-to-motif, finish/stop), intervention persistence and richer review UI remain. Promotion is explicit; source projects remain detached.                                      |

## Important production contracts

- Canonical Score remains authoritative. Symbolic musical positions stay rational until frame conversion.
- Score mutation and audio break reassembly are different services and cannot claim to change each other's identity model.
- Research providers receive detached snapshots. They never receive live UI widgets, the active project or an audio callback.
- Asset-derived and from-material operations bind to source fingerprints/hashes. Project/source material remains unchanged until explicit promotion.
- SectionMemory remains the primary musical history. No duplicate long-term memory database is introduced.
- Every applied decision records the operation and version, target, seed stream, source fingerprint, parameters, changed/preserved dimensions and outcome.
- Missing providers are surfaced as unavailable. No random fallback policies or fake progress states.
- No mandatory FluCoMa, cloud model or learned-model service has been added.

## Acceptance gates still open

1. Promote the tested preview integration into the strategy branch only after resolving PR #34's shared MainWindow conflict and reviewing the synthetic merge diff; then re-run the same four-job matrix on the updated target branch.
2. Receive and review CHEM-07 profile policy providers. Verify that each profile changes decisions coherently from brief/state/memory, not by selecting a static genre preset.
3. Finish M43 sample-derived and granular sonic environment providers and expose recipes in the existing Sound Object Workshop.
4. Implement typed, safe-boundary mid-session intervention commands and persist their results in the decision/session record.
5. Keep the preview/chemistry/strategy CI states separate. Preview CI run 47966954746 passed all four jobs; chemistry CI run 47966690260 passed. The target PR remains open and dirty; do not merge research into production implicitly.
6. Benchmark on target Windows hardware: procedural synthesis 5/30s; break mutation 4/8/16 bars and 5–15s; autonomous performance 30/180s. Record memory, CPU, render time, cancellation and checkpoint reopen.
7. Complete matched-level human listening sets with candidate IDs and notes. Structural tests do not establish that a rhythm or ambience sounds musically successful.

## Branch discipline

The M43–M46 foundation remains on `strategy/intelligent-creative-lab`. The disposable integration preview is `integration/chemistry-m44-preview` at tested head `c80257807873c17f74b79fd9ab03f4ddd6f9f8cd`. It was assembled from the strategy head `24b378e621285882115eaae8204c9391aa8edab6` and a chemistry PR #34 snapshot, then updated with the latest chemistry adapter fixes. PR #34 remains open, base `strategy/intelligent-creative-lab`, head `e8b00bf3a1125ed9dde2bd71d7e94a4ef1bec432`; GitHub still reports it `dirty` due to the shared MainWindow conflict. Neither chemistry nor strategy was merged, and `main` is unchanged.
