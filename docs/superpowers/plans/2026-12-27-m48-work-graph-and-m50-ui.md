# M48 Creative Work Graph and M50 Workspace Decluttering Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a project-scoped reference graph for creative lineage and make Reawarp's existing workspace navigation searchable and less crowded.

**Architecture:** M48 stores only typed references and lightweight metadata in ReawarpProject metadata; existing subsystems remain authoritative. M50 progressively improves the current PySide6 shell with a filterable navigator and shorter redundant copy.

**Tech Stack:** Python 3.10+, dataclasses, JSON validation, PySide6, pytest.

**Spec:** `docs/strategy/M48_CREATIVE_WORK_GRAPH.md` and `docs/strategy/M50_WORKSPACE_REDESIGN.md`

## Global Constraints

- Keep branch `strategy/intelligent-creative-lab`; do not create a branch or replace architecture.
- Preserve Score fingerprints and canonical domain payload ownership.
- No new runtime dependency, network service or graph database.
- Preserve workspace indices and shared MainWindow state.
- Defer broad acceptance/debugging until milestone implementation is complete; use focused regression tests and lightweight checks.

## Review Focus

- Unknown graph schema or malformed records must fail closed.
- Non-finite or non-JSON metadata must be rejected.
- Dangling/self relationships must be rejected without mutating project metadata.
- Filtering must not change workspace indices or lose page instances.
- Clearing search must restore all groups and entries.

---

### Task 1: M48-A1 project-scoped reference graph

**Files:**
- Create: `src/reawarp/creative_work_graph.py`
- Test: `tests/test_creative_work_graph.py`
- Modify: `docs/MILESTONES.md`

**Interfaces:**
- `CreativeWorkGraph.add_node(project, *, kind, ref_type, ref_id, label, metadata=None, created_at=None) -> dict`
- `CreativeWorkGraph.link(project, source_node_id, target_node_id, *, relation_type, evidence=None, created_at=None) -> dict`
- `CreativeWorkGraph.list_nodes(project) -> tuple[dict, ...]`
- `CreativeWorkGraph.list_edges(project) -> tuple[dict, ...]`

- [ ] Write tests for stable node IDs, idempotent edges, detached reads, validation, Score invariance and project archive round-trip.
- [ ] Run the focused tests and confirm expected missing-module failure.
- [ ] Implement the graph using project metadata only; canonical JSON and SHA-256 stable IDs.
- [ ] Run focused tests and the full suite.
- [ ] Record M48-A1 in the milestone ledger.

### Task 2: M50-A1 compact workspace navigation

**Files:**
- Modify: `src/reawarp/ui/navigation.py`
- Modify: `src/reawarp/ui/main_window.py`
- Modify: `src/reawarp/ui/pages/vocal_production.py`
- Create: `tests/test_navigation_filter.py`

**Interfaces:**
- `WorkspaceNavigator.set_filter(query: str) -> None`
- A clearable sidebar `QLineEdit` drives the navigator filter; page indices and stack contents remain unchanged.

- [ ] Write filtering tests for case-insensitive match, empty-group hiding and clear-to-restore.
- [ ] Run the focused test and confirm expected missing-method failure.
- [ ] Implement filtering and integrate the search field into the existing sidebar.
- [ ] Shorten the HIRO page's redundant introductory text.
- [ ] Run focused UI tests and the full suite.
- [ ] Record M50-A1 in the milestone ledger.

## Final verification

Run `pytest` and the repository's configured lint command. Inspect the final diff and confirm the branch head advanced only on `strategy/intelligent-creative-lab`. Do not claim full acceptance; this plan deliberately leaves broader acceptance/debugging for the consolidated post-milestone phase.
