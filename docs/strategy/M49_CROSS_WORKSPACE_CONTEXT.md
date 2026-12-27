# M49 — Cross-Workspace Creative Context

**Status:** M49-A1 retrieval foundation in implementation.
**Scope:** retrieve a bounded, project-local context around existing Creative Work Graph references.

## Intent

Make the M48 reference graph useful across workspaces. A Library asset, phrase candidate, transformation, decision or exported artifact should be able to retrieve its connected project context without copying the underlying domain objects.

## Retrieval contract

- Text search is explicit lexical substring matching over node label, reference type, reference ID and lightweight metadata.
- Optional node-kind and reference-type filters narrow the result.
- Results preserve graph insertion order; no hidden relevance score or artistic ranking is introduced.
- Neighborhood retrieval walks directed edges with an explicit direction (outgoing, incoming, both), depth and maximum node count.
- Optional relation-type filters restrict traversed edges.
- Context output contains detached node and edge records and identifies the requested root.
- Missing roots, invalid direction/depth/limit and unknown schema fail clearly.

## Boundaries

- Project-local only; no global index, cloud search, embeddings or external model.
- No automatic creator profiling or artistic-quality ranking.
- The graph remains a reference index; canonical Score, audio, material, proposal and review objects remain owned by their existing subsystems.
- Retrieval is read-only and does not mutate project metadata.

## Approaches

1. Build a semantic embedding index now — rejected because no model/license/runtime choice has been established and similarity is not identity or quality.
2. Query each workspace's private store independently — rejected because it fragments lineage and duplicates retrieval logic.
3. Add bounded lexical and graph-neighborhood retrieval over M48 — selected because it is deterministic, offline and preserves domain ownership.

## M49-A1 deliverable

A CreativeContextService with deterministic lexical search and bounded directed-neighborhood retrieval, covered for filtering, traversal direction, depth, limits, detached results and read-only behavior.
