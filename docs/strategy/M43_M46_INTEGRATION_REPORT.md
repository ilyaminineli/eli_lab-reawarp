# M43–M46 Autonomous Performance Machine — Integration Status

**Repository:** ilyaminineli/eli_lab-reawarp  
**Production branch:** strategy/intelligent-creative-lab  
**Chemistry branch:** chemistry (read-only dependency for this work)  
**Status date:** 8 December 2026  
**Status:** Production foundation in progress; machine is not yet an autonomous music generator.

## Executive status

The strategy branch now contains the production-side skeleton of the autonomous performance machine: procedural sound-source registration and sound-object schema v2, separate Score/audio mutation provider boundaries, versioned performance session records, an explicit chemistry-policy registry and deterministic decision validator, detached offline execution, checkpoint/resume, and an eleventh Qt Performance workspace.

The separation is deliberate. The eight behaviour profiles and musical mutation algorithms belong to the parallel chemistry workstream. The production shell has no fake/default profile policy and does not silently replace unavailable operations with random parameter changes. Until chemistry provides compatible policies and M43/M44 provide real production operation adapters, the Performance workspace remains correctly disabled.

## Branch ownership and research dependency

The chemistry head inspected for this report is 3f0a133486011c2e94e09fe92ee11db2226bd636. Its live research overview covers the rational polymetric weave, symbolic rupture gestures, source-break genealogy and listening workspaces. It also defines an explicit research gesture import flow into an editable M28 phrase: Replace or Add-as-layer, exact rational mapping, deterministic imported event IDs, M33 arrangement synchronisation, undo/redo, Gesture Archive/replay, and human Keep/Reject/Revise/Defer notes.

Chemistry's PRODUCTION_GESTURE_INTEGRATION.md explicitly says the archive/replay path remains a research-side prototype and does not introduce a second production candidate database or mutation service. CHEM-07 — Improvisational Behaviour — is still listed as future work. No production-compatible eight-profile policy provider is available at this inspected head.

Production adoption should therefore be an explicit adapter into Reawarp's canonical Score, M28 PhrasePlan, M33 Arrangement, candidate/variation lifecycle, Project archive and workers. The chemistry Qt research workspaces should not be copied into the strategy branch's production shell.

## Implemented foundations

| Milestone | Production pieces now present | Status / remaining work |
|---|---|---|
| M43 — Procedural Sound Objects & Sonic Environments | Explicit NumPy provider registry for noise, impulse and modal sources; aliases for existing M31 model names; JSON recipe parameters; schema v1→v2 migration; deterministic bounded rendering, cancellation and finite/shape checks; Workshop registry resolution with visible unknown-provider errors. | Foundation only. Granular, sample-derived, evolving ambience/environment providers; rich Workshop recipe controls; FDN integration recipes; 5/30s benchmarks and listening comparisons remain. |
| M44 — Rhythmic Mutation & Break Evolution | Separate versioned provider registries and detached proposal services for Score-native rhythm mutation and source-bound break reassembly. Exact Fraction beat positions, source fingerprints, target phrase/role boundaries, protected event identity, lock/freeze validation, event/frame budgets, fragment placements, and source/output hashes are validated. | No chemistry provider adapter is registered. The facades are not yet attached to the complete M28 candidate/variation/listening/review lifecycle. Production algorithm acceptance and 4/8/16-bar plus 5–15s break benchmarks remain. |
| M45 — Autonomous Performance Engine | Versioned PerformanceBrief, PerformanceState, PerformanceDecision, PerformanceRecord; eight profile identifiers; provider registry; deterministic director; stale revision/fingerprint and lock/freeze/pinned-motif validation; detached runner; operation allow-list; from-scratch/from-material source isolation; cancellation; atomic integrity-checked checkpoint/reopen and resume. | CHEM-07 profile policies and real M43/M44 operation providers are not yet registered. No autonomous session should start without them. Needs full replay/checkpoint/cancellation stress, 30s/180s resource benchmarks and listening. |
| M46 — Autonomous Performance Workspace | Eleventh Qt workspace integrated into existing MainWindow and cancellable worker system; session setup, macro controls, role locks, motif pins, phrase freezes, provider availability, status, decision history, checkpoint browse/resume, cancel and explicit output promotion. | Typed mid-session intervention queue (force mutation/transition, return-to-motif, finish/stop), intervention persistence and richer review UI remain. Promotion is explicit; source projects remain detached. |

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

1. Register reviewed chemistry adapters for accepted polymetric/rupture/break-genealogy APIs; test exact timing, deterministic output, source lineage, locks, frozen material, duplicate imports, M33 undo/redo and candidate lifecycle.
2. Receive and review CHEM-07 profile policy providers. Verify that each profile changes decisions coherently from brief/state/memory, not by selecting a static genre preset.
3. Finish M43 sample-derived and granular sonic environment providers and expose recipes in the existing Sound Object Workshop.
4. Implement typed, safe-boundary mid-session intervention commands and persist their results in the decision/session record.
5. Run the full strategy-branch CI matrix and chemistry's separate test suite; maintain independent branch status and never merge research into production implicitly.
6. Benchmark on target Windows hardware: procedural synthesis 5/30s; break mutation 4/8/16 bars and 5–15s; autonomous performance 30/180s. Record memory, CPU, render time, cancellation and checkpoint reopen.
7. Complete matched-level human listening sets with candidate IDs and notes. Structural tests do not establish that a rhythm or ambience sounds musically successful.

## Branch discipline

All production foundations described here are on strategy/intelligent-creative-lab. The chemistry branch remains a read-only source of research APIs during this work. main is unchanged by this integration work; PR #33 remains open and is not merged.