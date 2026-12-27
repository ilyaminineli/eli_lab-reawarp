# Autonomous Performance Machine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the production-side M43–M46 autonomous performance machine on `strategy/intelligent-creative-lab`, while leaving musical algorithms and behavioural profile policies to the parallel `chemistry` research branch.

**Architecture:** Reuse Reawarp's Sound Object Workshop, canonical Score, phrase/candidate services, section memory, transitions/endings, project/archive model and cancellable Qt workers. Add versioned provider and performance contracts around them. Chemistry algorithms enter through reviewed adapters; the strategy branch owns validation, deterministic orchestration, source isolation, persistence and UI.

**Tech Stack:** Python 3.10+, dataclasses/typing protocols, NumPy, existing Reawarp services, pytest, PySide6 UI extra. No new mandatory dependency.

**Spec:** `REAWARP_M43_M46_ENGINEERING_SPEC.md`; production/research boundary: `docs/strategy/CHEMISTRY_INTEGRATION_CONTRACT.md`.

## Global Constraints

- NumPy remains the only mandatory runtime dependency.
- The canonical Score remains authoritative and musical time stays rational until frame conversion.
- No FluCoMa, mandatory learned model, cloud inference or external network service.
- Pyo remains optional; native generation and project loading must work without it.
- No DSP or rendering on the GUI thread or audio callback.
- Source projects, source stems, source assets and frozen phrases remain immutable.
- Candidate generation and execution operate on detached snapshots.
- Decisions record source fingerprint, operation/version, parameters, named seed stream, changed/preserved dimensions and rationale.
- Existing phrase, candidate, section-memory, transition, ending, arrangement, archive and library services remain authoritative.
- Initial autonomous session duration remains bounded to 180 seconds.
- Chemistry branch is read-only; no cross-branch merge/copy during implementation.

## Review Focus

- An unsupported or stale chemistry provider must fail visibly without mutating the source project.
- A decision targeting a locked role, frozen phrase or out-of-scope event must be rejected before candidate execution.
- A cancellation during render must leave the last complete checkpoint reopenable.
- A resumed session must not repeat an already committed decision or advance a seed stream twice.
- An imported source asset with changed bytes must fail hash validation rather than be silently substituted.

---

### Task 1: M43 procedural provider registry and sound-object schema v2

**Files:**

- Create: `src/reawarp/synthesis/procedural_sources.py`
- Modify: `src/reawarp/synthesis/sound_object.py`
- Modify: `src/reawarp/synthesis/workshop.py`
- Test: `tests/test_procedural_sources.py`
- Modify: `tests/test_sound_object_contracts.py`

**Interfaces:**

- `ProceduralSourceRegistry.register(provider)`, `resolve(model_id)`, `available_models()`.
- `ProceduralSourceProvider.validate(parameters, context) -> dict`.
- `ProceduralSourceProvider.render(frame_count, sample_rate, channels, seed, parameters, context, cancel_event) -> ProceduralRenderResult`.
- `SoundObjectSource.source_parameters` is finite JSON-compatible data.
- New patches serialize as schema v2; `SoundObjectPatch.from_dict()` migrates v1 in memory without changing IDs, hashes, layers or transformation records.

- [ ] Write provider validation, alias resolution, deterministic render, channel/frame shape, cancellation, unknown-provider and schema migration tests.
- [ ] Run the new tests and verify they fail because the registry/schema/adapter is absent.
- [ ] Implement the minimal registry and built-in providers that preserve current documented v1 models as explicit aliases. No generic noise fallback.
- [ ] Replace implicit source-model substring matching in Workshop with registry resolution.
- [ ] Run focused tests and the full suite.
- [ ] Commit as `feat(m43): add explicit procedural source providers`.

### Task 2: M44 production mutation facade and chemistry adapters

**Files:**

- Create: `src/reawarp/composition/rhythm_evolution.py`
- Create: `src/reawarp/transforms/rhythm_mutation.py` (only if audio facade no longer fits existing pipeline)
- Create: `tests/test_rhythm_evolution_contracts.py`
- Create: `tests/test_break_mutation_contracts.py`
- Modify: `src/reawarp/composition/phrases.py` only for narrow candidate-registry integration.

**Interfaces:**

- `RhythmMutationSpec` contains algorithm/version, seed, target role/phrase, bounded controls, rational maximum displacement, locks and JSON parameters.
- `RhythmMutationProposal` contains detached Score, input fingerprint, changed/preserved IDs, seed lineage, operation/version and diagnostics.
- `BreakMutationSpec` and `BreakMutationProposal` bind recipes to source SHA-256, exact source windows, output hashes and fragment/placement ancestry.
- Provider protocols consume snapshots and return proposals; production service validates phrase/role boundaries and adds them to the existing candidate lifecycle.

- [ ] Write deterministic, rational timing, stale-source, event-identity, lock, source-immutability and duplicate/no-op tests.
- [ ] Verify tests fail against the absent production M44 facade.
- [ ] Implement production validation and provider registration without copying chemistry research algorithms.
- [ ] Add reviewed chemistry adapters only when the prototype APIs are stable and the production contracts are accepted.
- [ ] Run focused tests and the full suite.
- [ ] Commit as `feat(m44): add production rhythm mutation service boundary`.

### Task 3: M45 versioned performance domain records and provider boundary

**Files:**

- Create: `src/reawarp/composition/performance.py`
- Create: `src/reawarp/composition/performance_providers.py`
- Create: `src/reawarp/composition/performance_director.py`
- Create: `tests/test_performance_contracts.py`
- Create: `tests/test_performance_director.py`

**Interfaces:**

- `PerformanceBrief`, `PerformanceState`, `PerformanceDecision`, `PerformanceRecord` are immutable or copy-safe, versioned, serializable domain records.
- `PerformancePolicyProvider.next_action(brief, state, snapshot) -> PerformanceActionProposal`.
- `PerformanceDirector.next_decision(brief, state, snapshot) -> PerformanceDecision` validates permissions, profile, source revision, named seed and changed/preserved dimensions. It does not mutate projects, render audio or access the network.
- Eight profile IDs are fixed by the engineering spec; the actual musical policies come from chemistry, not hard-coded strategy-side genre presets.

- [ ] Write schema round-trip, invalid-range, unknown-version, deterministic-provider, stale-revision, role-lock and frozen-phrase tests.
- [ ] Verify tests fail before implementing the records/director.
- [ ] Implement versioned JSON-safe records and an explicit policy-provider registry.
- [ ] Implement the pure director validation/decision compiler; missing profiles/providers report capability unavailable.
- [ ] Run focused tests and the full suite.
- [ ] Commit as `feat(m45): add performance session models and director contracts`.

### Task 4: M45 detached runner, checkpoints and resume

**Files:**

- Create: `src/reawarp/core/performance_runner.py`
- Create: `src/reawarp/core/performance_checkpoint.py`
- Create: `tests/test_performance_runner.py`
- Create: `tests/test_performance_checkpoint.py`
- Modify: `src/reawarp/core/project.py` only if a narrow project metadata hook is necessary.

**Interfaces:**

- `PerformanceRunner.run(brief, *, source_project=None, cancel_event=None, progress=None) -> PerformanceResult`.
- `PerformanceExecutionBackend` owns narrow adapters to initial generation, M43/M44 action execution and final rendering; it never receives a live UI object.
- `PerformanceCheckpointStore.save(project, state, record, path, cancel_event=None) -> Path` writes a complete staging project and atomically publishes it.
- `PerformanceCheckpointStore.load(path, cancel_event=None)` validates/reopens the project and state before resume.
- From-material sessions clone/fingerprint input projects; no output action may write into original source assets or project directories.

- [ ] Write from-scratch, detached source, deterministic replay, atomic checkpoint/reopen, stop/cancel and decision-budget tests.
- [ ] Verify tests fail against the absent runner/checkpoint service.
- [ ] Implement bounded session loop and safe-boundary state transitions using existing engine/project/archive services.
- [ ] Run focused tests and the full suite.
- [ ] Commit as `feat(m45): add detached autonomous performance runner`.

### Task 5: M46 Performance workspace

**Files:**

- Create: `src/reawarp/ui/pages/performance.py`
- Modify: `src/reawarp/ui/main_window.py`
- Test: `tests/test_performance_page.py`

**Interfaces:**

- `PerformancePage` emits typed setup/start/stop/cancel/intervention signals and consumes immutable state/decision/result snapshots.
- MainWindow runs the runner through `CancellableRenderWorker`, applies results only on the UI thread and exposes the workspace alongside existing pages.
- Controls: session type, eight profile choices, tempo/duration/seed, CHAOS/DENSITY/MUTATION/SPACE, locks/freezes, force-transition/mutation, finish/stop/cancel and resume/review.
- UI shows actual resolved GenerationConfig values and actual decision history; no fabricated progress/visualizer.

- [ ] Write Qt signal, state-transition, lock-scope, cancellation and page-mounting tests.
- [ ] Verify tests fail before adding the Performance page/wiring.
- [ ] Implement the thin page and MainWindow worker/controller integration.
- [ ] Run offscreen Qt tests, compile and full suite.
- [ ] Commit as `feat(m46): add autonomous performance workspace`.

### Task 6: Cross-branch integration and acceptance

**Files:**

- Modify: `docs/strategy/M43_M46_SOURCE_TO_FEATURE_MATRIX.md`
- Create/update: `docs/strategy/M43_M46_INTEGRATION_REPORT.md`
- Create/update: benchmark and listening records under `docs/strategy/`.

- [ ] Review accepted chemistry algorithm contracts and their branch/test evidence.
- [ ] Implement explicit adapters; no direct production import of research-only prototypes.
- [ ] Verify determinism, detached source snapshots, checkpoint reopen, optional-Pyo fallback and the full CI matrix.
- [ ] Capture 5/30-second procedural, 4/8/16-bar break, and 30/180-second performance benchmarks on target Windows hardware.
- [ ] Record human listening notes with candidate IDs and context; do not assign a scalar artistic quality score.
- [ ] Report all remaining gates honestly; do not mark M43–M46 complete on compile/test evidence alone.
