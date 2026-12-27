"""M48 project-scoped index of creative work and lineage references.

The graph stores typed references, never copies of canonical domain payloads.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Mapping

CREATIVE_WORK_GRAPH_SCHEMA_VERSION = 1
CREATIVE_WORK_GRAPH_METADATA_KEY = "creative_work_graph"
CREATIVE_WORK_NODE_KINDS = frozenset({
    "work", "material", "transformation", "candidate",
    "context", "decision", "artifact",
})


def _json_copy(value: Any, field_name: str) -> Any:
    try:
        return json.loads(json.dumps(
            value, sort_keys=True, ensure_ascii=False,
            separators=(",", ":"), allow_nan=False,
        ))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be finite JSON-compatible data") from exc


def _digest(value: Any) -> str:
    encoded = json.dumps(
        value, sort_keys=True, ensure_ascii=False,
        separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _timestamp(value: str | None) -> str:
    if value is None:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")
    result = str(value).strip()
    if not result:
        raise ValueError("created_at cannot be empty")
    return result


def _required(value: str, field_name: str) -> str:
    result = str(value).strip()
    if not result:
        raise ValueError(f"{field_name} cannot be empty")
    return result


class CreativeWorkGraph:
    """Append-only project metadata graph of typed references and evidence."""

    def _state(self, project: Any) -> dict[str, Any]:
        metadata = getattr(project, "metadata", None)
        if not isinstance(metadata, dict):
            raise ValueError("Reawarp project metadata must be an object")
        state = metadata.get(CREATIVE_WORK_GRAPH_METADATA_KEY)
        if state is None:
            return {
                "schema_version": CREATIVE_WORK_GRAPH_SCHEMA_VERSION,
                "nodes": [],
                "edges": [],
            }
        if not isinstance(state, dict):
            raise ValueError("creative work graph must be an object")
        if state.get("schema_version") != CREATIVE_WORK_GRAPH_SCHEMA_VERSION:
            raise ValueError("unsupported creative work graph schema")
        nodes, edges = state.get("nodes"), state.get("edges")
        if not isinstance(nodes, list) or not isinstance(edges, list):
            raise ValueError("creative work graph nodes and edges must be lists")
        if any(not isinstance(item, dict) for item in nodes + edges):
            raise ValueError("creative work graph records must be objects")
        node_ids = [item.get("node_id") for item in nodes]
        edge_ids = [item.get("edge_id") for item in edges]
        if any(not isinstance(value, str) or not value for value in node_ids):
            raise ValueError("creative work graph nodes require IDs")
        if any(not isinstance(value, str) or not value for value in edge_ids):
            raise ValueError("creative work graph edges require IDs")
        if len(node_ids) != len(set(node_ids)) or len(edge_ids) != len(set(edge_ids)):
            raise ValueError("creative work graph IDs must be unique")
        known = set(node_ids)
        for edge in edges:
            if edge.get("source_node_id") not in known or edge.get("target_node_id") not in known:
                raise ValueError("creative work graph contains a dangling edge")
        return _json_copy(state, "creative work graph")

    def _save(self, project: Any, state: dict[str, Any]) -> None:
        project.metadata = {
            **project.metadata,
            CREATIVE_WORK_GRAPH_METADATA_KEY: _json_copy(state, "creative work graph"),
        }

    def add_node(
        self,
        project: Any,
        *,
        kind: str,
        ref_type: str,
        ref_id: str,
        label: str,
        metadata: Mapping[str, Any] | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        """Add a stable reference node; repeated identical identity is idempotent."""
        node_kind = _required(kind, "kind").casefold()
        if node_kind not in CREATIVE_WORK_NODE_KINDS:
            raise ValueError(f"unsupported creative work node kind: {node_kind}")
        reference_type = _required(ref_type, "ref_type")
        reference_id = _required(ref_id, "ref_id")
        node_label = _required(label, "label")
        node_metadata = _json_copy(dict(metadata or {}), "node metadata")
        identity = {
            "kind": node_kind,
            "ref_type": reference_type,
            "ref_id": reference_id,
        }
        node_id = "cwg-" + _digest(identity)[:24]
        state = self._state(project)
        existing = next(
            (item for item in state["nodes"] if item["node_id"] == node_id),
            None,
        )
        payload = {
            **identity,
            "node_id": node_id,
            "label": node_label,
            "metadata": node_metadata,
        }
        if existing is not None:
            comparable = {key: existing.get(key) for key in payload}
            if comparable != payload:
                raise ValueError("node identity conflicts with existing graph node")
            return _json_copy(existing, "graph node")
        node = {**payload, "created_at": _timestamp(created_at)}
        state["nodes"].append(node)
        self._save(project, state)
        return _json_copy(node, "graph node")

    def link(
        self,
        project: Any,
        source_node_id: str,
        target_node_id: str,
        *,
        relation_type: str,
        evidence: Mapping[str, Any] | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        """Add a directed evidence-bearing edge; exact duplicates are idempotent."""
        source = _required(source_node_id, "source_node_id")
        target = _required(target_node_id, "target_node_id")
        if source == target:
            raise ValueError("cannot link a node to itself")
        relation = _required(relation_type, "relation_type")
        edge_evidence = _json_copy(dict(evidence or {}), "edge evidence")
        state = self._state(project)
        known = {item["node_id"] for item in state["nodes"]}
        if source not in known or target not in known:
            raise ValueError("unknown graph node in relationship")
        identity = {
            "source_node_id": source,
            "target_node_id": target,
            "relation_type": relation,
            "evidence": edge_evidence,
        }
        edge_id = "cwge-" + _digest(identity)[:24]
        existing = next(
            (item for item in state["edges"] if item["edge_id"] == edge_id),
            None,
        )
        if existing is not None:
            return _json_copy(existing, "graph edge")
        edge = {**identity, "edge_id": edge_id, "created_at": _timestamp(created_at)}
        state["edges"].append(edge)
        self._save(project, state)
        return _json_copy(edge, "graph edge")

    def index_project_references(self, project: Any) -> dict[str, int]:
        """Index M47 material archive and M36 review references atomically.

        Only stable IDs, concise labels and lightweight descriptors enter the
        graph. Canonical annotation values, proposal payloads, audio and Score
        events remain in their owning archive/review/project records.
        """
        metadata = getattr(project, "metadata", None)
        if not isinstance(metadata, dict):
            raise ValueError("Reawarp project metadata must be an object")

        archive = metadata.get("material_archive")
        if archive is not None:
            if not isinstance(archive, dict) or archive.get("schema_version") != 1:
                raise ValueError("unsupported material archive schema")
            for field_name in ("assets", "related_materials", "relationships"):
                records = archive.get(field_name, [])
                if not isinstance(records, list) or any(
                    not isinstance(item, dict) for item in records
                ):
                    raise ValueError(f"material archive {field_name} must be a list of objects")
        else:
            archive = {"assets": [], "related_materials": [], "relationships": []}

        review_log = metadata.get("m36_review_log")
        if review_log is not None:
            if not isinstance(review_log, dict) or review_log.get("schema_version") != 1:
                raise ValueError("unsupported M36 review log schema")
            review_records = review_log.get("records")
            if not isinstance(review_records, list) or any(
                not isinstance(item, dict) for item in review_records
            ):
                raise ValueError("M36 review records must be a list of objects")
        else:
            review_records = []

        # Work on a detached metadata holder. A malformed late record cannot
        # leave half of the project graph indexed.
        working_metadata: dict[str, Any] = {}
        existing_graph = metadata.get(CREATIVE_WORK_GRAPH_METADATA_KEY)
        if existing_graph is not None:
            working_metadata[CREATIVE_WORK_GRAPH_METADATA_KEY] = existing_graph
        working_project = SimpleNamespace(metadata=working_metadata)

        work_node = self.add_node(
            working_project,
            kind="work",
            ref_type="reawarp_project",
            ref_id="project",
            label="Reawarp project",
            metadata={"source": "project_metadata"},
        )

        material_nodes: dict[str, dict[str, Any]] = {}
        material_records = [
            (record, True) for record in archive["assets"]
        ] + [
            (record, False) for record in archive["related_materials"]
        ]
        for record, used_in_project in material_records:
            asset_id = _required(record.get("asset_id", ""), "material asset_id")
            sha256 = str(record.get("sha256") or "").strip()
            revision_ref = f"{asset_id}:{sha256}" if sha256 else asset_id
            file_name = str(record.get("file_name") or asset_id).strip()
            node = self.add_node(
                working_project,
                kind="material",
                ref_type="sample_library_asset_revision",
                ref_id=revision_ref,
                label=file_name or asset_id,
                metadata={"asset_id": asset_id, "sha256": sha256},
            )
            material_nodes[asset_id] = node
            if used_in_project:
                self.link(
                    working_project,
                    node["node_id"],
                    work_node["node_id"],
                    relation_type="used_in_project",
                    evidence={"source": "material_archive"},
                )

            for annotation in record.get("annotations", []):
                if not isinstance(annotation, dict):
                    raise ValueError("material annotations must be objects")
                annotation_id = _required(
                    annotation.get("annotation_id", ""), "annotation_id"
                )
                namespace = str(annotation.get("namespace") or "annotation").strip()
                author_type = str(annotation.get("author_type") or "unknown").strip()
                context_node = self.add_node(
                    working_project,
                    kind="context",
                    ref_type="material_annotation",
                    ref_id=annotation_id,
                    label=namespace or "Material annotation",
                    metadata={
                        "namespace": namespace,
                        "author_type": author_type,
                        "author": annotation.get("author"),
                        "created_at": annotation.get("created_at"),
                    },
                )
                self.link(
                    working_project,
                    node["node_id"],
                    context_node["node_id"],
                    relation_type="annotated_with",
                    evidence={"author_type": author_type},
                )

        for relationship in archive["relationships"]:
            relationship_id = _required(
                relationship.get("relationship_id", ""), "relationship_id"
            )
            source_asset = _required(
                relationship.get("source_asset_id", ""), "source_asset_id"
            )
            target_asset = _required(
                relationship.get("target_asset_id", ""), "target_asset_id"
            )
            if source_asset not in material_nodes or target_asset not in material_nodes:
                raise ValueError(
                    "material archive relationship references an unindexed asset"
                )
            relation_type = _required(
                relationship.get("relation_type", ""), "relation_type"
            )
            evidence = relationship.get("evidence") or {}
            if not isinstance(evidence, dict):
                raise ValueError("material relationship evidence must be an object")
            self.link(
                working_project,
                material_nodes[source_asset]["node_id"],
                material_nodes[target_asset]["node_id"],
                relation_type=relation_type,
                evidence={
                    "material_relationship_id": relationship_id,
                    "source": "material_archive",
                    "evidence": evidence,
                },
                created_at=relationship.get("created_at"),
            )

        for record in review_records:
            review_id = _required(record.get("review_id", ""), "review_id")
            proposal_id = _required(record.get("proposal_id", ""), "proposal_id")
            proposal = record.get("proposal")
            decision = record.get("decision")
            if not isinstance(proposal, dict) or not isinstance(decision, dict):
                raise ValueError("M36 review proposal and decision must be objects")
            status = _required(record.get("status", ""), "review status")
            if status not in {"approved", "rejected"}:
                raise ValueError("M36 review status must be approved or rejected")
            phrase_id = str(proposal.get("phrase_id") or "").strip()
            operation = str(proposal.get("operation") or "creative proposal").strip()
            candidate_node = self.add_node(
                working_project,
                kind="candidate",
                ref_type="m36_proposal",
                ref_id=proposal_id,
                label=" · ".join(part for part in (operation, phrase_id) if part),
                metadata={
                    "phrase_id": phrase_id or None,
                    "operation": operation,
                    "source_fingerprint": record.get("source_fingerprint"),
                },
            )
            decision_node = self.add_node(
                working_project,
                kind="decision",
                ref_type="m36_review",
                ref_id=review_id,
                label=f"{status} · {proposal_id}",
                metadata={
                    "status": status,
                    "recorded_at": record.get("recorded_at"),
                    "decision": decision.get("decision"),
                },
            )
            self.link(
                working_project,
                candidate_node["node_id"],
                decision_node["node_id"],
                relation_type="reviewed_by",
                evidence={"status": status},
            )
            self.link(
                working_project,
                decision_node["node_id"],
                work_node["node_id"],
                relation_type="decision_in",
            )

        project.metadata = {
            **metadata,
            CREATIVE_WORK_GRAPH_METADATA_KEY:
                working_project.metadata[CREATIVE_WORK_GRAPH_METADATA_KEY],
        }
        return {
            "materials": len(material_nodes),
            "annotations": sum(
                len(record.get("annotations", [])) for record in archive["assets"]
            ),
            "relationships": len(archive["relationships"]),
            "reviews": len(review_records),
            "nodes": len(self.list_nodes(project)),
            "edges": len(self.list_edges(project)),
        }

    def list_nodes(self, project: Any) -> tuple[dict[str, Any], ...]:
        """Return detached nodes in insertion order."""
        return tuple(_json_copy(item, "graph node") for item in self._state(project)["nodes"])

    def list_edges(self, project: Any) -> tuple[dict[str, Any], ...]:
        """Return detached edges in insertion order."""
        return tuple(_json_copy(item, "graph edge") for item in self._state(project)["edges"])
