"""M49 deterministic, bounded retrieval over the project Creative Work Graph."""
from __future__ import annotations

import json
from collections import deque
from collections.abc import Iterable
from typing import Any

from reawarp.creative_work_graph import (
    CREATIVE_WORK_NODE_KINDS,
    CreativeWorkGraph,
)


class CreativeContextService:
    """Read-only lexical and neighborhood retrieval for one Reawarp project."""

    def __init__(self, graph: CreativeWorkGraph | None = None) -> None:
        self._graph = graph or CreativeWorkGraph()

    @staticmethod
    def _limit(value: int, field_name: str, maximum: int = 500) -> int:
        try:
            result = int(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{field_name} must be an integer from 1 to {maximum}") from exc
        if result < 1 or result > maximum:
            raise ValueError(f"{field_name} must be from 1 to {maximum}")
        return result

    @staticmethod
    def _normalise_kinds(kinds: Iterable[str] | None) -> set[str] | None:
        if kinds is None:
            return None
        selected = {str(kind).strip().casefold() for kind in kinds}
        if not selected or any(not kind for kind in selected):
            raise ValueError("kinds must contain non-empty node kinds")
        unknown = selected - CREATIVE_WORK_NODE_KINDS
        if unknown:
            raise ValueError("unsupported creative work node kind: " + ", ".join(sorted(unknown)))
        return selected

    def search_nodes(
        self,
        project: Any,
        query: str,
        *,
        kinds: Iterable[str] | None = None,
        ref_type: str | None = None,
        limit: int = 50,
    ) -> tuple[dict[str, Any], ...]:
        """Find graph nodes by lexical substring; preserve graph insertion order."""
        needle = str(query).strip().casefold()
        if not needle:
            raise ValueError("query cannot be empty")
        maximum = self._limit(limit, "limit")
        selected_kinds = self._normalise_kinds(kinds)
        selected_ref_type = (
            str(ref_type).strip().casefold() if ref_type is not None else None
        )
        if selected_ref_type == "":
            raise ValueError("ref_type cannot be empty")

        matches: list[dict[str, Any]] = []
        for node in self._graph.list_nodes(project):
            if selected_kinds is not None and node["kind"] not in selected_kinds:
                continue
            if selected_ref_type is not None and node["ref_type"].casefold() != selected_ref_type:
                continue
            searchable = " ".join((
                node["label"],
                node["ref_type"],
                node["ref_id"],
                json.dumps(node.get("metadata", {}), sort_keys=True, ensure_ascii=False),
            )).casefold()
            if needle in searchable:
                matches.append(node)
                if len(matches) >= maximum:
                    break
        return tuple(matches)

    def collect_context(
        self,
        project: Any,
        root_node_id: str,
        *,
        direction: str = "both",
        depth: int = 1,
        relation_types: Iterable[str] | None = None,
        max_nodes: int = 100,
    ) -> dict[str, Any]:
        """Collect a bounded directed neighborhood around an existing graph node."""
        selected_direction = str(direction).strip().casefold()
        if selected_direction not in {"outgoing", "incoming", "both"}:
            raise ValueError("direction must be outgoing, incoming or both")
        maximum_depth = self._limit(depth, "depth", maximum=3)
        maximum_nodes = self._limit(max_nodes, "max_nodes")
        root = str(root_node_id).strip()
        if not root:
            raise ValueError("root_node_id cannot be empty")

        selected_relations = None
        if relation_types is not None:
            selected_relations = {str(value).strip() for value in relation_types}
            if not selected_relations or any(not value for value in selected_relations):
                raise ValueError("relation_types must contain non-empty values")

        nodes = self._graph.list_nodes(project)
        node_by_id = {node["node_id"]: node for node in nodes}
        if root not in node_by_id:
            raise ValueError(f"unknown graph node: {root}")
        edges = self._graph.list_edges(project)

        selected_node_ids = {root}
        selected_nodes = [node_by_id[root]]
        selected_edges: list[dict[str, Any]] = []
        selected_edge_ids: set[str] = set()
        queue: deque[tuple[str, int]] = deque([(root, 0)])

        while queue:
            current_id, current_depth = queue.popleft()
            if current_depth >= maximum_depth:
                continue
            for edge in edges:
                if selected_relations is not None and edge["relation_type"] not in selected_relations:
                    continue
                source = edge["source_node_id"]
                target = edge["target_node_id"]
                if selected_direction == "outgoing":
                    if source != current_id:
                        continue
                    neighbour = target
                elif selected_direction == "incoming":
                    if target != current_id:
                        continue
                    neighbour = source
                else:
                    if source == current_id:
                        neighbour = target
                    elif target == current_id:
                        neighbour = source
                    else:
                        continue

                if neighbour not in selected_node_ids and len(selected_nodes) >= maximum_nodes:
                    continue
                if edge["edge_id"] not in selected_edge_ids:
                    selected_edges.append(edge)
                    selected_edge_ids.add(edge["edge_id"])
                if neighbour not in selected_node_ids:
                    selected_node_ids.add(neighbour)
                    selected_nodes.append(node_by_id[neighbour])
                    queue.append((neighbour, current_depth + 1))

        return {
            "root_node_id": root,
            "direction": selected_direction,
            "depth": maximum_depth,
            "nodes": tuple(selected_nodes),
            "edges": tuple(selected_edges),
        }
