# M45-A1 Autonomous Musical Development Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Make the existing Performance workspace run a bounded autonomous phrase-development session using eight deterministic musical profiles and actual Score-to-audio transformations.

**Architecture:** Add pure policy providers and a transparent phrase-candidate evaluator, then connect them to one registered M28 phrase-development operation. The operation modifies a detached Score, freezes the chosen M28 candidate, rerenders event-backed stems and returns provenance for the existing M45 runner. MainWindow installs the built-in providers without changing explicit promotion semantics.

**Tech Stack:** Python 3.10+, NumPy, dataclasses, Fraction, existing Reawarp ScoreRenderer, M28 phrase lifecycle, M45 policy/operation registries, PySide6 workspace.

**Spec:** `docs/strategy/M45_MUSICAL_QUALITY_ENGINE.md`

## Global Constraints

- Keep Score authoritative and preserve exact rational quarter-note beats.
- Keep M28 phrase identity, freeze/branch lineage and unrelated-event invariants.
- Keep generation/rendering on cancellable workers; never synthesize on the GUI/audio callback.
- Preserve detached source project semantics; promotion stays explicit.
- Use deterministic named seed streams; never use process-randomized hash() or the global RNG.
- Do not add mandatory dependencies.
- Keep the existing 180-second session cap and registered-operation allow-list.

## Review Focus

- Empty/silent phrases and phrases with only one event: the policy must progress without invalid transformations.
- Short/incomplete phrase spans and overlapping or non-contiguous phrase summaries: selection must remain monotonic and bounded.
- A candidate that removes the last event for a voice: its old rendered audio must not remain as stale stem content.
- Mono source roles, absent event-backed roles and specialist non-Score ambience/texture stems: rendering must preserve channel/frame contracts and leave unrelated stems intact.
- Cancellation or renderer failure after candidate creation: no candidate may be committed and the prior project/source fingerprint must remain unchanged.

---

### Task 1: Phrase summary snapshot and deterministic profile policies

**Files:**

- Create: `src/reawarp/composition/performance_policies.py`
- Modify: `src/reawarp/core/performance_runner.py`
- Test: `tests/test_performance_policies.py`

**Interfaces:**

- Consumes: `PerformancePolicyProvider.propose_action(brief, state, snapshot)`; `PerformanceActionProposal`; M28 `PhrasePlan`; `SectionMemory`.
- Produces: `register_builtin_performance_policies(registry) -> tuple[str, ...]`; one provider for each supported profile; snapshot diagnostics key `phrase_summaries`.

- [x] **Step 1: Write failing tests** for eight-profile registration, profile-specific transformation families/weights, deterministic proposals, monotonic next-phrase selection, memory-informed return selection and safe handling of empty phrases.
- [x] **Step 2: Run the focused tests** and verify failure occurs because the built-in policy module/diagnostic field is missing.
- [x] **Step 3: Add bounded phrase summaries** to `ReawarpPerformanceBackend.build_snapshot`, keeping them JSON-compatible and derived from the canonical Score's M28 PhrasePlan.
- [x] **Step 4: Implement pure profile policies** with deterministic named streams, per-profile transformation sets and exposed preference weights. Select the next eligible phrase at or after `state.position_beats`, excluding user-frozen phrases.
- [x] **Step 5: Run focused tests** and verify every profile differs from the others for the same fixture while remaining deterministic.
- [x] **Step 6: Commit** `feat: add built-in autonomous musical policies`.

### Task 2: Multi-objective phrase quality and real Score-to-audio operation

**Files:**

- Create: `src/reawarp/composition/performance_quality.py`
- Create: `src/reawarp/core/performance_operations.py`
- Test: `tests/test_performance_quality.py`
- Test: `tests/test_performance_operations.py`

**Interfaces:**

- Consumes: Task 1's phrase summaries; `build_phrase_candidate_batch`; `freeze_phrase_candidate`; `ReawarpEngine.render_score`.
- Produces: `evaluate_phrase_candidate(...)`; `rank_phrase_candidates(...)`; `PhraseDevelopmentOperation`; `register_builtin_performance_operations(registry, engine=...)`.

- [x] **Step 1: Write failing quality tests** for finite metric vectors, identity/novelty/rhythmic/density/anchor dimensions and deterministic Pareto-plus-profile-weight ranking.
- [x] **Step 2: Run the focused quality tests** and verify the expected missing-import failures.
- [x] **Step 3: Implement metric extraction and deterministic ranking**; retain each component metric and profile weight in the returned evaluation record.
- [x] **Step 4: Write failing operation tests** proving a phrase-only Score edit, candidate freeze lineage, exact Fraction progress, fresh event-backed stem audio, stable frame/channel count, preservation of non-Score stems and no source mutation.
- [x] **Step 5: Implement `PhraseDevelopmentOperation.apply`**: build candidate batch, evaluate/rank it, freeze the winner, rerender the Score with the existing project config, replace Score-backed roles (using silence for a now-empty role), preserve unrelated specialty stems, update legacy events/metadata and return candidate/quality provenance.
- [x] **Step 6: Run focused tests** and verify cancellation, renderer errors and source immutability.
- [x] **Step 7: Commit** `feat: select and render phrase developments`.

### Task 3: Persist selected candidate provenance and wire the desktop workspace

**Files:**

- Modify: `src/reawarp/core/performance_runner.py`
- Modify: `src/reawarp/ui/main_window.py`
- Modify: `src/reawarp/ui/pages/performance.py`
- Test: `tests/test_performance_runner.py`
- Test: `tests/test_performance_page.py`
- Test: `tests/test_performance_runtime.py`

**Interfaces:**

- Consumes: Task 1 policies; Task 2 operation; existing `PerformanceExecutionResult`, `PerformanceDecision` and `PerformanceState`.
- Produces: decision fields `candidate_ids` and `selected_candidate_id` populated from the executed operation; recent operation records carrying quality diagnostics; default MainWindow registrations.

- [x] **Step 1: Write failing runner/UI tests** for candidate provenance persistence, recent operation history, all-eight-profile capability discovery and Start enabled with the built-in `develop_phrase@1` operation.
- [x] **Step 2: Run the focused tests** and verify the expected failures.
- [x] **Step 3: Extend `PerformanceExecutionResult`** with validated candidate lineage and quality diagnostics; teach the runner to copy them into the applied decision and bounded `recent_operations`.
- [x] **Step 4: Register defaults in MainWindow** and update PerformancePage copy so it no longer says external Chemistry providers are required.
- [x] **Step 5: Run the complete test suite** and desktop smoke workflow.
- [x] **Step 6: Commit** `feat: wire autonomous musical development into Performance workspace`.

### Task 4: Source matrix and milestone acceptance record

**Files:**

- Modify: `docs/strategy/M43_M46_SOURCE_TO_FEATURE_MATRIX.md`
- Modify: `docs/strategy/M43_M46_INTEGRATION_REPORT.md`
- Test: full repository suite and GitHub Actions smoke matrix.

- [x] **Step 1: Update source-to-feature status** with exact modules, interfaces and acceptance limits; leave cross-family reassembly explicitly open as a multi-source M44 contract.
- [x] **Step 2: Run full tests and CI** on the final branch head; inspect every matrix result.
- [x] **Step 3: Record actual verification results** without treating CI as proof of musical quality.
- [x] **Step 4: Commit** `docs: record M45-A1 musical development acceptance`.

## Completion record

- Final implementation head before this record: `7c08e7453171ee0b01bb3b75c5c89216870451cd`.
- Verification: `python -m pytest -q` — **210 passed** on Python 3.10, 3.11, 3.12 and 3.14; Windows regression also passed.
- Desktop smoke: all four Python interpreter jobs passed with the built-in eight-profile registry and `develop_phrase@1` enabled.
- End-to-end runtime: the real M45 runner developed both phrases of a detached two-phrase project, recorded both selected candidate/quality records and left the source project fingerprint unchanged.
- Final review: author self-review (no independent reviewer/subagent tool available). No Critical or Important issue was identified in the reviewed diff. This is weaker than an independent review and should be considered during PR review.
- Explicitly deferred from M45-A1: true cross-family break reassembly, typed mid-session interventions, target-Windows 30s/180s resource benchmarks and matched-level human listening. Cross-family break genealogy needs a multi-source provenance contract; it is not simulated by merging unrelated sample buffers.
