# Chemistry ↔ Production Integration Contract

**Repository:** `ilyaminineli/eli_lab-reawarp`  
**Production branch:** `strategy/intelligent-creative-lab`  
**Research branch:** `chemistry`  
**Baseline:** 8 December 2026  
**Status:** Contract for the live strategy/chemistry split. A disposable combined validation branch exists at `integration/chemistry-m44-preview`; that preview does not change the live branches.

## 1. Ownership boundary

The two branches are complementary and must stay independent while their APIs are still being validated.

| `chemistry` owns                                             | `strategy/intelligent-creative-lab` owns                                            |
| ------------------------------------------------------------ | ----------------------------------------------------------------------------------- |
| Musical algorithm research and prototypes                    | Production M43–M46 services and lifecycle                                           |
| Rhythmic grammars, polymeter, rupture and break genealogy    | Procedural source registry and sound-object schema migration                        |
| Motif identity, phrase evolution and musical memory policies | Production Score/break mutation service boundaries and candidate integration        |
| Ambient composition logic and transformation recipes         | Autonomous Performance records, runner, checkpoints and project/archive integration |
| Performance personalities and decision policies              | Qt Performance workspace, worker control and review workflow                        |
| Reproducible experiments and listening evaluation            | Production acceptance, packaging, migration and regression tests                    |

The production branch must not recreate algorithms merely because the research branch currently calls them prototypes. It should provide stable production contracts, validate their invariants, and adapt accepted implementations into the canonical Reawarp services.

## 2. Live research-branch inventory

The current `chemistry` head inspected for this contract is `3f0a133486011c2e94e09fe92ee11db2226bd636` (8 December 2026). It has advanced independently from the production branch and is not merged.

### CHEM-02 — rational polymetric weave

`src/reawarp/composition/rhythm_research.py` defines `PolymetricLayer`, `PolymetricWeaveResult` and `build_polymetric_weave(start_beats, end_beats, layers, *, seed, max_events)`.

It returns detached `MusicalEvent` values with exact `Fraction` beat positions, per-layer diagnostics, protected steps and named deterministic streams. It is a research generator, not a Score mutation service: it does not own a production Score snapshot, phrase candidate lifecycle, project mutation or archive provenance.

### CHEM-03 — symbolic rupture and source-break genealogy

`src/reawarp/composition/rupture_research.py` describes four detached phrase gestures: `shatter`, `burst_gap`, `stutter_return` and `collapse`.

`src/reawarp/composition/break_genealogy.py` defines source-bound `BreakGenealogy`, `BreakFragment`, `ReassemblyRecipe`, `FragmentPlacement` and `apply_fragment_reassembly`. The source waveform is fingerprinted and retained read-only; reassembly modes are `cutup`, `fracture`, `stutter_return` and `reverse_call`.

These are research transformations, not yet the production M44 API. They do not own the production candidate store, variation workflow, worker lifecycle, sample-library persistence or project archive.

### CHEM-02 / CHEM-03 — research workspaces and gesture import

The latest research overview also exposes the polymetric weave and rupture prototypes through a Qt Rhythm & Rupture workspace, and the source-break work through a Break Listening Lab. These are detached audition/research surfaces. They reuse existing ScoreRenderer, AudioPreview, offline rendering, frame lineage and listening manifests; they do not make a research comparison into an automatic production choice.

docs/chemistry/PRODUCTION_GESTURE_INTEGRATION.md defines an explicit import path from research gesture to an editable M28 phrase. A user selects a target non-frozen phrase and chooses Replace or Add as a rhythmic layer. Timing is mapped with an exact rational scale; imported event IDs are deterministic and duplicate imports are rejected. Active M33 arrangements synchronise clips and retain undo/redo audit snapshots. The chemistry Gesture Archive stores versioned recipes and source/applied-event fingerprints, can replay a gesture without mutating the project, and records human Keep/Reject/Revise/Defer notes.

This is more than a detached algorithm demo, but the chemistry document still explicitly classifies it as a research-side archive/replay prototype. It does not add a second production candidate database or mutation service. Production adoption remains through the strategy branch M44 adapters and existing M28/M33/candidate services; do not copy the chemistry Qt workspace into the production shell or create a parallel candidate lifecycle.

### CHEM-07 — autonomous behaviour

The research delegation assigns performance personalities, their decision tendencies, memory behaviour and musical development policies to chemistry. The live research overview still lists CHEM-07 — Improvisational Behaviour as a future package. No production-compatible profile policy provider is exposed at this chemistry head. The Performance workspace therefore reports all eight profile identifiers unavailable until chemistry publishes an explicit provider contract.

## 3. Production integration contracts

These are the production-side boundaries. Research implementations are adopted through adapters only after their signatures, constraints, determinism and listening evidence have been reviewed.

### 3.1 M43 — procedural source providers

Production ownership: `synthesis/procedural_sources.py`, `synthesis/sound_object.py`, `synthesis/workshop.py`.

A provider declares a stable model ID and version, validates a JSON-compatible parameter object, and renders a bounded float32 buffer from an explicit seed. The registry resolves model IDs and explicit aliases. Missing providers must raise a visible capability error; they must never silently substitute noise.

The sound-object schema owns recipe persistence and v1→v2 migration. A chemistry ambient recipe may later register as a provider, but it may not create another sound-object catalogue, renderer or project format.

### 3.2 M44 — production mutation services

Production ownership: the canonical Score, phrase candidate and existing break pipeline. Production adapters own validation, candidate IDs, staleness checks, lock enforcement, lineage and detached outputs.

The production API must distinguish:

- Score-native operations, with rational `Fraction` beat positions and event identity;
- source-audio operations, with frame-accurate source windows, source/output hashes and fragment ancestry.

A Score provider consumes an immutable Score snapshot and a bounded, versioned mutation spec, then returns a detached Score proposal plus changed/preserved event IDs and diagnostics. A break provider consumes a verified source snapshot/fingerprint and returns a detached audio artifact plus its recipe and lineage.

The production service—not the chemistry prototype—integrates both result types with the existing `PhrasePlan`, candidate/fingerprint checks, `VariationBatchService`, listening context and explicit user selection. No second candidate database is permitted.

### 3.3 M45 — policy provider and autonomous runner

Production ownership: `composition/performance.py`, `composition/performance_director.py` and `core/performance_runner.py`.

Chemistry supplies the musical policy provider for the eight behaviour profiles. Production supplies the versioned brief/state/decision/record contracts, deterministic provider boundary, permission and invariant validation, candidate execution, bounded session loop, cancellation, checkpointing, project isolation and persistence.

A policy provider proposes a typed action from a brief, state and immutable snapshot. It does not mutate a project or render audio. The production director validates the proposal and compiles it into an inspectable `PerformanceDecision`. The runner applies decisions only through production M43/M44/composition services.

If no compatible chemistry policy provider is installed, the capability is reported as unavailable. Do not hide the missing provider behind random parameter changes or a fake autonomous mode.

### 3.4 M46 — workspace

Production ownership: `ui/pages/performance.py` and narrow `MainWindow` integration. The page emits typed commands and renders actual M45 state/decision records. It must not contain musical decision logic or DSP.

Existing worker, audio-preview, Sound Object, Phrase, Variation and Arrangement infrastructure remains authoritative.

## 4. Integration sequence and gates

1. **M43 provider registry/schema:** explicit provider contract, current legacy aliases, schema migration, source immutability, deterministic finite render and cancellation tests.
2. **M44 production facade:** immutable Score/audio inputs, candidate/lineage integration and provider adapters. Adopt chemistry prototypes only after their production-facing contracts are reviewed.
3. **M45 domain records/director boundary:** versioned models, validated profile provider interface, deterministic decisions and explicit unavailable-provider behavior.
4. **M45 runner/checkpoints:** from-scratch and detached-from-material sessions, budget enforcement, safe-boundary cancellation, atomic checkpoint/reopen and provenance.
5. **M46 workspace:** setup, controls, status, decisions, timeline, manual interventions, resume/review and routing to existing workspaces.
6. **Integration acceptance:** full tests, no-Pyo path, deterministic replay, source immutability, target-Windows benchmarks and human listening.

## 5. Non-negotiable cross-branch rules

- Work on `strategy/intelligent-creative-lab` only for the production implementation.
- Treat `chemistry` as read-only while its research APIs are in flight.
- Do not merge, cherry-pick or copy chemistry commits into the production branch as a shortcut.
- Do not import chemistry research modules directly into production code until the algorithm and adapter contract have been reviewed and accepted.
- Preserve canonical Score, exact rational timing, existing phrase/candidate lifecycle, source hashes and project/archive model.
- Do not add FluCoMa, learned-model or cloud dependencies.
- Never let the research provider write to a live project, GUI widget or audio callback.
- Every adopted algorithm must declare version, input/output, seed behavior, bounds, determinism, changed/preserved dimensions and failure modes.
- Keep structural/statistical diagnostics separate from human judgements of musical quality.
