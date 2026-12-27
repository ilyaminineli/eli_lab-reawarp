"""M48 project-scoped index of creative work and lineage references.

The graph stores typed references, never copies of canonical domain payloads.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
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

    def list_nodes(self, project: Any) -> tuple[dict[str, Any], ...]:
        """Return detached nodes in insertion order."""
        return tuple(_json_copy(item, "graph node") for item in self._state(project)["nodes"])

    def list_edges(self, project: Any) -> tuple[dict[str, Any], ...]:
        """Return detached edges in insertion order."""
        return tuple(_json_copy(item, "graph edge") for item in self._state(project)["edges"])
