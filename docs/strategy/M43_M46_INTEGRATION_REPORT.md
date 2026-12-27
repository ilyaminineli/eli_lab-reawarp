# M43–M46 Autonomous Performance Machine — Integration Status

**Repository:** ilyaminineli/eli_lab-reawarp  
**Production branch:** strategy/intelligent-creative-lab  
**Chemistry branch:** chemistry (read-only dependency for this work)  
**Status date:** 8 December 2026  
**Status:** M45-A1 autonomous musical development is implemented and CI-verified on `work/m45-musical-quality`; integration into `strategy/intelligent-creative-lab` is pending the user's branch-integration choice. `main` remains unchanged.

## Executive status

The production strategy branch contains the M43 procedural sound-object foundation and M44 Chemistry adapters. The polymetric phase weave, rhythmic rupture and source-break genealogy providers are registered in the actual MainWindow services and route validated results into the existing M28 PhraseCandidate and M23 VariationCandidate lifecycles. The autonomous Performance domain, detached runner, cancellation and checkpoint contracts are also present.

M45-A1 now adds built-in deterministic policies for all eight Performance profiles, phrase summaries sourced from the canonical M28 plan, transparent multi-objective candidate ranking, and a real `develop_phrase@1` Score-to-audio operation. The MainWindow registers these providers by default, so the existing Performance workspace can start an autonomous session. Applied decisions retain candidate IDs and selected quality metrics. The session develops a detached output to policy completion or its configured duration/budgets; promotion into the active project remains explicit. The final verification run (GitHub Actions run `48064373618`) passed Windows regression and the Python 3.10, 3.11, 3.12 and 3.14 jobs; each reported **210 passing tests**, including the end-to-end two-phrase runtime test and desktop smoke check.

This is a bounded musical-quality milestone, not a claim that every requested musical capability is complete. Cross-family break reassembly remains a separate M44 extension because the current genealogy model is anchored to one source recording at a time. Matched-level human listening and target-Windows 30s/180s performance measurements are also still required.

## Branch ownership and research dependency

The chemistry head inspected for this report is 3f0a133486011c2e94e09fe92ee11db2226bd636. Its live research overview covers the rational polymetric weave, symbolic rupture gestures, source-break genealogy and listening workspaces. It also defines an explicit research gesture import flow into an editable M28 phrase: Replace or Add-as-layer, exact rational mapping, deterministic imported event IDs, M33 arrangement synchronisation, undo/redo, Gesture Archive/replay, and human Keep/Reject/Revise/Defer notes.

Chemistry's PRODUCTION_GESTURE_INTEGRATION.md explicitly says the archive/replay path remains a research-side prototype and does not introduce a second production candidate database or mutation service. CHEM-07 — Improvisational Behaviour — is still listed as future work. No production-compatible eight-profile policy provider is available at this inspected head.

Production adoption should therefore be an explicit adapter into Reawarp's canonical Score, M28 PhrasePlan, M33 Arrangement, candidate/variation lifecycle, Project archive and workers. The chemistry Qt research workspaces should not be copied into the strategy branch's production shell.

## Implemented foundations

| Milestone                                           | Production pieces now present                                                                                                                                                                                                                                                                                                                                                                                                                                                      | Status / remaining work                                                                                                                                                                                                                                                                                  |
| --------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| M43 — Procedural Sound Objects & Sonic Environments | Explicit NumPy provider registry for noise, impulse and modal sources; aliases for existing M31 model names; JSON recipe parameters; schema v1→v2 migration; deterministic bounded rendering, cancellation and finite/shape checks; Workshop registry resolution with visible unknown-provider errors.                                                                                                                                                                             | Foundation only. Granular, sample-derived, evolving ambience/environment providers; rich Workshop recipe controls; FDN integration recipes; 5/30s benchmarks and listening comparisons remain.                                                                                                           |
| M44 — Rhythmic Mutation & Break Evolution           | Production strategy registers `polymetric_phase_weave@1`, `rhythmic_rupture_grammar@1` and `break_fragment_genealogy@1` in the real M44 registries. Score outputs are validated and wrapped as M28 phrase candidates; audio outputs retain placement IDs/ancestry and source/output hashes, then become M23 stem variation candidates. Stale-region rejection, frozen phrase/anchor protection, whole-phrase membership and source immutability are tested.                        | The existing genealogy service still handles one source recording per reassembly. Cross-family composition needs a multi-source ancestry model, source-family compatibility/contrast rules and explicit transition records. Target Windows benchmarks and matched listening remain.                      |
| M45 — Autonomous Performance Engine                 | Versioned performance domain, eight registered built-in policies, M28 phrase summaries, SectionMemory-aware phrase selection, five-dimensional quality vectors, deterministic non-dominated/profile-weighted ranking, real Score-to-audio phrase development, selected-candidate provenance, bounded session execution and checkpoint history. Final CI run 48064373618 passed 210 tests per interpreter and Windows regression, including the two-phrase end-to-end runtime test. | M45-A1 is verified on `work/m45-musical-quality`; PR/integration is pending the user's choice. Remaining: cross-family break integration, typed mid-session intervention commands, long-session checkpoint/cancellation stress, target-Windows 30s/180s resource benchmarks and matched-level listening. |
| M46 — Autonomous Performance Workspace              | Existing Qt workspace is wired to built-in profiles and `develop_phrase@1`; setup, macro controls, role locks, motif pins, phrase freezes, live status, decision history, checkpoint browse/resume, cancellation and explicit output promotion are available.                                                                                                                                                                                                                      | Richer intervention queue (force transition, return-to-motif, finish/stop), richer review UI and listening report remain. Source projects stay detached and promotion remains explicit.                                                                                                                  |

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

1. M45-A1 CI is verified on Windows and Python 3.10/3.11/3.12/3.14 (210 tests per job); branch integration and PR review remain pending.
2. Implement multi-source cross-family break genealogy with explicit source IDs, family labels, source hashes, per-source fragment offsets, ancestry and cross-source transition records. Do not approximate this by concatenating unrelated loops.
3. Add typed, safe-boundary mid-session interventions and persist each command/outcome in the decision/session record.
4. Benchmark on target Windows hardware: procedural synthesis 5/30s; break mutation 4/8/16 bars and 5–15s; autonomous performance 30/180s. Record memory, CPU, render time, cancellation and checkpoint reopen.
5. Complete matched-level human listening sets for phrase developments and cross-family reassemblies. Structural metrics and CI do not establish musical success.
6. Continue M43 sample-derived/granular sonic environment providers and richer Sound Object Workshop recipes.

## Branch discipline

- Canonical production target: `strategy/intelligent-creative-lab`.
- This M45-A1 implementation is isolated on `work/m45-musical-quality`; it is not merged yet.
- M44 Chemistry adapters are part of the production strategy branch; the research workspaces remain integrated through provider and candidate lifecycle boundaries.
- The work branch is based on strategy head `75bd3db12ab2563dc2ae522ba06a73ee1363d606` as inspected on 8 December 2026.
- `main` is unchanged.
