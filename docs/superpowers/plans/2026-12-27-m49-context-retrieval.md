# M49 Cross-Workspace Context Retrieval Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Provide deterministic, bounded retrieval of graph records and their connected creative context across Reawarp workspaces.

**Architecture:** A read-only service queries the M48 project metadata graph. It returns detached references and edges; no domain payload is duplicated and no external index is introduced.

**Tech Stack:** Python 3.10+, existing CreativeWorkGraph, pytest.

**Spec:** docs/strategy/M49_CROSS_WORKSPACE_CONTEXT.md

## Global Constraints

- Stay on strategy/intelligent-creative-lab.
- Project-local and offline; no new dependencies.
- Preserve canonical domain ownership and Score fingerprints.
- No quality ranking, embeddings or creator profiling.
- Bounded graph traversal; default depth 1 and maximum depth 3.

## Review Focus

- Invalid roots and malformed graph state must fail clearly.
- Incoming/outgoing direction must be respected.
- Cycles must not cause repeated nodes or infinite traversal.
- Node limits must not return edges to omitted nodes.
- Returned data must be detached and retrieval must not mutate project metadata.

---

### Task 1: M49-A1 CreativeContextService

**Files:**
- Create: src/reawarp/creative_context.py
- Test: tests/test_creative_context.py

**Interfaces:**
- search_nodes(project, query, *, kinds=None, ref_type=None, limit=50) -> tuple[dict, ...]
- collect_context(project, root_node_id, *, direction="both", depth=1, relation_types=None, max_nodes=100) -> dict

- [x] Write failing tests for lexical filters, deterministic order, direction, depth, cycles, limits, detached results and read-only behavior.
- [x] Run focused tests and confirm missing-module failure.
- [x] Implement bounded traversal over CreativeWorkGraph.
- [x] Run focused tests and the full suite (369 passed on Windows and Python 3.10–3.14).
- [x] Record M49-A1 in the milestone ledger.

## Final verification

Run pytest, compileall and Ruff. Broader creative acceptance remains deferred until the planned implementation milestones are complete.
