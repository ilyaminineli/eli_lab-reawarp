# 02 — Intelligence architecture review

Design or review one proposed intelligence capability for Reawarp against the current source tree.

Target capability: [INSERT ONE CAPABILITY]
Creative problem to solve: [INSERT THE REAL CREATIVE PROBLEM]
Current branch/commit: [INSERT]
Related milestone: [INSERT M36–M42]

## Required analysis

1. Trace the existing code path that owns the relevant data and execution.
2. Identify the smallest valid integration seam. Reuse the existing Score, project, sample library, candidate and listening services wherever possible.
3. State what remains canonical and immutable.
4. Propose the minimum typed contracts and schema versions needed.
5. Separate deterministic logic from optional model inference.
6. Define provider capability, model revision, license, offline mode, caching, preprocessing and uncertainty metadata where ML is involved.
7. Define proposal validation, user approval, command application, rollback and stale-revision behaviour.
8. Show one end-to-end sequence with UI, service, data model, executor, persistence and tests.
9. Compare the proposal against a simpler rule-based baseline and explain why the new abstraction is warranted.
10. Identify migration, performance, packaging, Windows, accessibility, privacy and license risks.

## Required contracts

At minimum specify:

- inputs and exact revision identity;
- outputs and schema;
- validation and hard invariants;
- deterministic seed policy;
- provenance and artifact hashes;
- cancellation/error states;
- user-visible diff/preview;
- approval and rollback boundary;
- tests and measurable acceptance evidence.

## Constraints

- No mandatory ML dependency.
- No model writes to the project.
- No source or frozen candidate mutation.
- No generic agent framework unless this task proves it necessary.
- No replacement of the canonical Score.
- No arbitrary graph/routing system without a demonstrated use case.
- No artistic quality scalar.
- Do not add speculative abstractions for future domains.

## Deliverables

Return architecture sketch, typed API/schema examples, module ownership map, sequence diagram (Mermaid if useful), migration strategy, test matrix, performance budget, risks and a recommendation: build / prototype / defer / reject.
