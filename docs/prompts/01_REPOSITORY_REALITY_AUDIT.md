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
3. Inspect the recursive tracked tree for `tests/` or `test/` paths and compare it with `pyproject.toml` pytest `testpaths`.
4. Inspect the latest main and relevant PR workflow runs, job steps and logs. Report whether install, compilation, pytest collection, actual test execution and later smoke steps succeeded independently. Treat zero tests collected as a blocker; never describe the workflow as a passing test suite.
5. Inspect current code for M27–M34 and verify each milestone claim against symbols, actual consumer call paths, tracked tests and human acceptance evidence.
6. Trace the actual path from user intent to GenerationConfig, composition plan, Score, render, candidate, listening, arrangement, archive and export.
7. Inspect project schemas and migration fixtures. Find the current source of truth for IDs, revisions, seeds, provenance, sample references and render hashes.
8. Determine whether any current services can be reused for proposal validation, candidate comparison, semantic asset search or experiment history.
9. Identify contradictions, dead code, docs drift, duplicate abstractions and untested boundaries.
10. Run or inspect tests only within the available environment. State clearly what was executed versus only inspected. If the tracked test tree is absent or no test is collected, do not infer coverage from historical CI or docs; record the issue as M35-blocking and propose restoration of meaningful tests.
11. Trace the M27 Generator flow explicitly: CompositionIntentEditor → MainWindow generation and project metadata → ReawarpEngine.generate → load/restore. Separate that delivered GenerationConfig path from undeveloped local event/pattern/phrase/section mutation scheduling; do not schedule duplicate Generator integration.
12. Produce an evidence register: claim, status, file/symbol/consumer/test, current CI evidence, missing evidence, risk and recommendation.
13. End with a prioritized M35 closure list that starts with test-suite/CI restoration when collection is empty or missing.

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
