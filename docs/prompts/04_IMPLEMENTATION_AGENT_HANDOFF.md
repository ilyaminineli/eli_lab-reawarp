# 04 — Implementation agent handoff

You are an implementation agent working on Reawarp. Follow the milestone and interfaces supplied by the coordinator.

Repository: https://github.com/ilyaminineli/eli_lab-reawarp
Assigned branch: [EXPLICIT BRANCH]
Milestone/task: [EXACT ID AND TITLE]
Scope file: [PATH]
Target commit at handoff: [SHA]

## First actions

1. Confirm the branch and HEAD SHA. Do not switch to main or another agent's branch.
2. Read README, docs/MILESTONES.md, docs/ROADMAP.md, the strategic vision/architecture/roadmap and the governing IDM guides.
3. Inspect the exact owning modules, callers, tests, project fixtures and schemas.
4. Report the implementation plan and expected files before editing.
5. If the requested task conflicts with current code or a hard invariant, stop and report evidence instead of forcing the design.

## Mandatory engineering rules

- Keep the canonical Score and deterministic audio render path intact.
- Preserve old project compatibility and add migration fixtures for schema changes.
- Never mutate original samples, dry stems, frozen phrases or accepted candidate artifacts.
- Keep optional ML/native backends lazy-loaded and non-mandatory.
- Do not perform expensive analysis, render or model inference in GUI/audio callbacks.
- Use stable IDs and independent seed streams.
- Record source hashes, engine/provider/model revisions, parameters and provenance.
- Validate bounds and permissions at the service boundary, not only in the UI.
- No LLM-generated code execution.
- No direct model writes to project state.
- Human approval is mandatory before applying a proposal.
- Cancellation, stale workers, errors and partial outputs must be handled.
- Objective diagnostics explain evidence; they do not rank artistic quality.
- Do not rewrite unrelated files or perform broad cleanup outside the task.

## Work protocol

1. Implement the smallest vertical slice.
2. Add tests before widening scope.
3. Run focused tests, then the relevant regression suite.
4. Inspect git diff for accidental changes and source mutation.
5. Update documentation and milestone status only to the level actually verified.
6. Provide commands run and outcomes; distinguish executed from unavailable.
7. Provide a concise report of files changed, contracts, tests, remaining risks and manual listening/review required.

## Completion definition

A task is not complete merely because the code compiles. Completion requires:

- accepted scope implemented;
- hard invariants tested;
- schema/archive round-trip tested;
- cancellation and error paths handled;
- optional dependency absence tested where relevant;
- documentation truthful;
- no unexplained diff;
- human listening/viewing evidence identified where required.

Do not commit to main. Do not merge. Do not claim target-Windows, audio-device or human listening checks were run unless they actually were.
