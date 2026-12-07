# 01 — Repository reality audit

Audit the current Reawarp repository before implementation.

Repository: https://github.com/ilyaminineli/eli_lab-reawarp
Strategic baseline:
- docs/strategy/INTELLIGENT_CREATIVE_LAB_VISION.md
- docs/strategy/INTELLIGENCE_ARCHITECTURE.md
- docs/strategy/ROADMAP_M35_M42.md

## Tasks

1. Record branch name, HEAD SHA, last 20 commits, open PRs/issues, CI status and relevant branch protections.
2. Map the repository tree to the actual application architecture. Identify public APIs, package ownership, UI pages, persistence, renderers, workers, services and test modules.
3. Inspect current code for M27–M34 and verify each milestone claim against symbols, call paths and tests.
4. Trace the actual path from user intent to GenerationConfig, composition plan, Score, render, candidate, listening, arrangement, archive and export.
5. Inspect project schemas and migration fixtures. Find the current source of truth for IDs, revisions, seeds, provenance, sample references and render hashes.
6. Determine whether any current services can be reused for proposal validation, candidate comparison, semantic asset search or experiment history.
7. Identify contradictions, dead code, docs drift, duplicate abstractions and untested boundaries.
8. Run or inspect tests only within the available environment. State clearly what was executed versus only inspected.
9. Produce an evidence register: claim, status, file/symbol/test, missing evidence, risk and recommendation.
10. End with a prioritized M35 closure list.

## Rules

- Current code and tests outrank README claims and old roadmap prose.
- Never infer a capability from a class or design note without tracing its consumer.
- Do not modify code or files during this audit.
- Do not create a new architecture just because the old one is unfamiliar.
- Do not mark human listening, Windows performance or model-license acceptance as complete based on unit tests.
- Keep uncertainty explicit.

## Output

Return:
- branch/commit and audit scope;
- architecture map;
- M27–M34 status matrix;
- test/CI and runtime facts;
- current integration seams;
- contradictions and risks;
- ranked next actions;
- files that should be updated (with proposed wording).
