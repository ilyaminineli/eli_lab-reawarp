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
