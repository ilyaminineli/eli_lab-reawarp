# M36 Proposal Kernel — first vertical slice

**Status:** core transaction slice implemented on `strategy/intelligent-creative-lab`.

This slice wraps the existing M28 phrase candidate generator and immutable Score freeze/restore operations. It deliberately does not add a second mutation engine, a model dependency, or automatic active-project mutation.

## Transaction

1. A caller supplies a source Score revision, phrase ID, seed, one requested operation and a policy.
2. The proposal service creates exactly one deterministic M28 candidate.
3. Validation checks the current source fingerprint, mutation permission, operation allowlist, event resource bounds and unrelated-event invariance.
4. A human decision is recorded as approve or reject with timestamp and rationale.
5. Only an approval tied to the same source fingerprint can be executed.
6. Execution returns a detached Score, adds the proposal/decision/freeze record to `m36_experiment_log`, and leaves the input Score untouched.
7. Restore uses the existing phrase restoration contract and appends a restoration record.

## Boundaries

- No LLM, embedding model, external network or new runtime dependency.
- The canonical Score remains authoritative; phrase spans remain references into it.
- Existing source assets and dry stems are not rewritten.
- UI integration and full archive round-trip are follow-up slices.
- A rejection is retained in the returned decision record; persistence of rejected records into the project experiment log needs a caller-owned save action and is not yet wired into the UI.

## Verification

Run:

```bash
python -m pytest -q tests/test_m36_proposal_kernel.py tests/test_phrase_candidate_contracts.py
```

Full CI remains the acceptance gate after this implementation commit.


## M36-A2 implementation checkpoint — 18 December 2026

**Status:** M36-A2 contract slice implemented and CI-verified on `strategy/intelligent-creative-lab`; UI/archive acceptance continues in M36-A3.

### Typed contracts

The existing proposal module now exposes versioned, JSON-round-trippable records:

- `AuthoredValue`: `specified`, `unknown`, `declined`, and `not_applicable` are distinct states. Non-specified states cannot carry a guessed value.
- `AuthoredIntent`: creator-authored purpose, context, desired effects and named constraints.
- `IdentitySpec` / `IdentityDimension`: project-specific dimensions with independent `preserve`, `may_vary`, `optional`, `may_break` or `unspecified` permission.
- `RealisationSpec`: source/provider/method/parameter information plus an explicit `current`, `target` or `reference` role, kept separate from identity.
- `ObservationRecord`: source revision, method, findings, context, uncertainty, limitations, observer and time.
- `InterpretationRecord`: a sourced interpretation linked to attached observations, with author kind, alternatives and limitations.
- `DecisionRecord`: the existing explicit approve/reject transaction record, now also carrying `decided_by`.

These contracts supplement rather than replace M28's measurable motif feature vocabulary. A creator-authored dimension set is work-specific; it is not inferred from the global feature list.

### Candidate identity delta and validation

When an IdentitySpec is supplied, the proposal derives a transparent delta with four distinct result groups:

- **changed** — the operation changes a dimension that the creator marked may-vary/optional;
- **preserved** — M28's operation contract declares the dimension unchanged;
- **uncertain** — the dimension is not covered by the operation's current feature contract, or its change permission was not specified;
- **explicitly-broken** — the creator marked the changed dimension may-break.

A change to a dimension marked `preserve` is a validation error. `may_break` is not silently treated as a failure; it is reported as an explicit authored permission. Unknown/declined authored values are retained as-is and are not filled from analysis.

Observation records whose source revision differs from the proposal's current Score produce a warning, not an automatic deletion or overwrite. Interpretations must reference observations attached to the same proposal.

### Provenance and compatibility

The optional `authored_context`, `observations`, `interpretations` and `identity_delta` fields are additive to the existing proposal payload. They use their own nested contract schema version and do not change the canonical Score schema. Applied proposal records remain in Score metadata under `m36_experiment_log`, and the regression slice verifies Score.to_dict()/Score.from_dict() round-trip.

The M36 fingerprint now removes volatile `performance` and `render_provenance` metadata before hashing, matching the M28 Score fingerprint semantics. Authored metadata remains part of the fingerprint.

### Regression coverage added

`tests/test_m36_proposal_kernel.py` now covers state distinctions, contract round-trips, preservation enforcement, explicit identity-breaking, uncertain dimensions, realisation/observation/interpretation separation, orphan observation rejection, decision authorship and stable Score fingerprint behaviour.

### Remaining M36-A2/A3 work

- Run the branch-head regression matrix and fix any failures.
- Add a focused Library/Workbench/UI presentation for authored intent and identity deltas without exposing unnecessary internal parameters.
- Ensure reject decisions can be persisted through an explicit project save action (M36-A3); they are not yet written to project history automatically.
- Complete full project archive export/reopen coverage for applied and rejected experiments, including context and observation references.
- Add user-facing inspect/export/delete controls for project-scoped review records.


### M36-A2 CI acceptance — 18 December 2026

Branch-head PR workflow [#50317799924](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50317799924) completed successfully on `7c7d8dd3640eaa78cb17158b36c2adba1d700a0e`.

- Windows regression: passed.
- Linux Python 3.10, 3.11, 3.12 and 3.14: passed.
- Python 3.12 full regression: **286 passed**.
- This verifies compile, regression and configured smoke steps on the tested branch head. It does not claim user-facing UI integration or full review-log export/delete acceptance; those remain M36-A3.


## M36-A3 implementation checkpoint — project-scoped review store

**Status:** persistence service and regression coverage implemented; branch-head CI and user-facing integration pending.

`src/reawarp/composition/m36_reviews.py` adds `M36ReviewStore`. Review records are kept under `project.metadata["m36_review_log"]`, which the existing project archive already serializes in `project.json`. The musical Score remains unchanged when a review is recorded, linked, listed, exported or deleted; this avoids invalidating phrase candidates just because a review note changed.

The service provides:
- `record_decision`: validates the exact current project Score revision and persists approve/reject, the proposal contract, validation report and caller-supplied review context.
- `list_reviews` / `get_review`: detached read-only inspection.
- `link_execution`: links applied/restored execution provenance to one exact approved review.
- `export_reviews`: returns a portable JSON export with no embedded audio.
- `delete_review`: explicitly deletes one selected review record.

Repeated identical record requests are idempotent. Unknown log schema versions, malformed records, stale proposals and mismatched executions fail explicitly. The store is project-scoped; no global creator profile or inferred preference model is introduced.

`tests/test_m36_review_store.py` covers approve/reject persistence, execution linking, project export/reopen, Score and project-fingerprint immutability, detached exports, explicit deletion, stale decisions and unsupported schema versions.

**Still open for M36-A3:** run the current regression matrix, add UI entry points for inspect/export/delete, test the full desktop save/reopen workflow, and make deletion/export visible and predictable to the creator. The service does not silently auto-save the project; the owning UI/workflow must save/export the project after a review action.


### Persistence boundary correction — M36-A3

The earlier M36-A2 checkpoint described the approved proposal record as being appended to Score metadata. That was an intermediate implementation and is superseded.

The current contract is:

- The canonical Score stores M28 phrase freeze/restore structure only.
- `CreativeProposalService.apply/restore` return detached execution provenance; they do not write authored intent, review decisions or freeform rationale to Score metadata.
- `M36ReviewStore` is the single persistent owner of full proposal/review context in `ReawarpProject.metadata["m36_review_log"]`.
- Execution linkage stores only the execution-specific freeze or restoration details, not a second copy of the proposal and decision payload.
- Explicit deletion removes the only current durable full review record; legacy `m36_experiment_log` values from earlier builds remain legacy data and are not silently rewritten.

This keeps review history project-scoped and deletable without changing the musical Score or its fingerprint.


### Phrase Workbench integration — M36-A3

The current Phrase Workbench now exposes an explicit `REJECT CANDIDATE` action. It records the selected M28 candidate and creator rationale in the active project's M36 review log without changing Score.

The existing `FREEZE SELECTED` action is now the explicit approval path: create an M36 proposal around the selected M28 candidate, validate it against the current Score, record the creator's approval, execute the bounded phrase operation, link the execution to the review, and render the returned Score through the existing project path. It does not create a parallel candidate store or bypass M28.

`RESTORE BASE` uses M36 restoration provenance. Where the freeze has an M36 proposal reference, restoration is appended to the same review's execution history rather than replacing the approval or applied result.

The UI's audition context and whether a comparison render is present are saved as context metadata. The system does not infer that a listening comparison was level-matched or completed merely because a review was recorded.

A focused offscreen test is added at `tests/test_m36_review_workbench_ui.py`. Full branch-head CI and end-to-end desktop save/reopen acceptance remain the gate.
