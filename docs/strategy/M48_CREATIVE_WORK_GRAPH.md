# M48 — Creative Work Graph

**Status:** M48-A1–A2 implemented.
**Scope:** project-scoped index of creative entities and their relationships.

## Intent

Give Reawarp a navigable map of the creative work around its canonical domain objects. A graph node points to an existing object by typed reference; it must never copy or replace a Score, audio buffer, SoundObjectPatch, material archive, proposal, review or exported artifact.

## Node vocabulary

The first schema supports: `work`, `material`, `transformation`, `candidate`, `context`, `decision`, and `artifact`. Every node has a stable ID, kind, typed reference (`ref_type` + `ref_id`), short label, optional finite JSON metadata and creation timestamp. Reference identity is opaque to the graph; owning subsystems remain authoritative.

## Relationships

Edges are directed and typed. They connect existing graph node IDs and may carry finite JSON evidence. Self-edges and references to missing nodes are rejected. Duplicate identical edges are idempotent. The graph preserves multiple valid paths and does not calculate a universal quality score or collapse conflicting interpretations.

## Persistence and safety

The graph is stored under `ReawarpProject.metadata["creative_work_graph"]`, so normal project export/reopen carries it without changing Score fingerprints. Schema versioning is explicit. Reads return detached data. Invalid schemas, duplicate IDs, non-finite JSON, blank identifiers and dangling edges fail closed.

## Boundaries

- No duplicate storage of canonical domain payloads.
- No automatic inference of creator identity, taste, intent or artistic quality.
- No automatic application of proposals or decisions.
- No cloud dependency or model runtime.
- Project-scoped data only; no global cross-project index in this milestone.

## Approaches

1. Copy complete objects into a graph database — rejected because it creates competing sources of truth and heavy migrations.
2. Introduce an external graph database — rejected because it adds deployment and offline complexity before a demonstrated need.
3. Store a lightweight typed reference graph in project metadata — selected because it reuses existing project portability and keeps each domain model authoritative.

## M48-A1 deliverable

A typed, validated, deterministic project metadata graph with node/edge CRUD-by-append APIs, detached reads, idempotent insertion and project archive round-trip coverage.


## M48-A2 — Existing project archive and review references

Add an explicit, idempotent indexing operation that projects M47 material archive records and M36 review history into graph references:

- Material assets and related-material references become revision-addressed material nodes.
- Material annotations become context reference nodes; annotation values remain in the material archive.
- Material relationships become directed graph edges with their relationship ID retained in evidence.
- M36 proposals become candidate nodes; review decisions become decision nodes linked to their proposal and project.
- A project/work node provides the local root.
- The operation is atomic on invalid source metadata, repeatable without duplicate nodes/edges, and never copies audio, Score events or complete proposal payloads.

M48-A2 indexes M47 material archive and M36 review records into typed references. See the milestone ledger for implementation and verification details.
