import pytest

from reawarp.creative_work_graph import (
    CREATIVE_WORK_GRAPH_METADATA_KEY,
    CreativeWorkGraph,
)
from reawarp.core.project import ReawarpProject
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score
from fractions import Fraction


def _score():
    return Score(
        title="Graph fixture",
        events=(
            MusicalEvent("note-a", "lead", Fraction(0), Fraction(1, 4), "note", pitch=60),
        ),
        metadata={"sample_rate": 22_050, "render_stems": ["kick"]},
    )


def test_graph_adds_stable_typed_references_without_copying_domain_payload(small_project):
    graph = CreativeWorkGraph()
    small_project.score = _score()
    before = small_project.to_score().to_dict()

    first = graph.add_node(
        small_project, kind="material", ref_type="sample_library_asset",
        ref_id="asset-001", label="Metallic transient",
        metadata={"role": "kick"},
    )
    second = graph.add_node(
        small_project, kind="material", ref_type="sample_library_asset",
        ref_id="asset-001", label="Metallic transient",
        metadata={"role": "kick"},
    )

    assert first == second
    assert first["node_id"].startswith("cwg-")
    assert first["kind"] == "material"
    assert first["ref_id"] == "asset-001"
    assert "audio" not in first and "score" not in first
    assert small_project.to_score().to_dict() == before


def test_graph_links_are_directional_idempotent_and_reads_are_detached(small_project):
    graph = CreativeWorkGraph()
    source = graph.add_node(
        small_project, kind="material", ref_type="asset", ref_id="a",
        label="Source",
    )
    target = graph.add_node(
        small_project, kind="transformation", ref_type="operation",
        ref_id="granular-print-1", label="Granular print",
    )
    edge = graph.link(
        small_project, source["node_id"], target["node_id"],
        relation_type="transformed_into",
        evidence={"operation": "granular_resynthesis", "seed": 42},
    )
    assert graph.link(
        small_project, source["node_id"], target["node_id"],
        relation_type="transformed_into",
        evidence={"operation": "granular_resynthesis", "seed": 42},
    ) == edge
    assert graph.list_edges(small_project)[0]["source_node_id"] == source["node_id"]
    detached = graph.list_nodes(small_project)
    detached[0]["metadata"]["tamper"] = True
    assert "tamper" not in graph.list_nodes(small_project)[0]["metadata"]


def test_graph_rejects_dangling_self_edges_and_invalid_json_without_mutation(small_project):
    graph = CreativeWorkGraph()
    source = graph.add_node(
        small_project, kind="work", ref_type="project", ref_id="work-1",
        label="Work",
    )
    before = dict(small_project.metadata)
    with pytest.raises(ValueError, match="unknown graph node"):
        graph.link(
            small_project, source["node_id"], "missing",
            relation_type="references",
        )
    with pytest.raises(ValueError, match="cannot link a node to itself"):
        graph.link(
            small_project, source["node_id"], source["node_id"],
            relation_type="references",
        )
    with pytest.raises(ValueError, match="finite JSON"):
        graph.add_node(
            small_project, kind="context", ref_type="context", ref_id="bad",
            label="Bad", metadata={"score": float("nan")},
        )
    assert small_project.metadata == before


def test_graph_rejects_unknown_schema_and_duplicate_identity_conflicts(small_project):
    graph = CreativeWorkGraph()
    graph.add_node(
        small_project, kind="candidate", ref_type="candidate", ref_id="c1",
        label="Candidate",
    )
    with pytest.raises(ValueError, match="conflicts with existing graph node"):
        graph.add_node(
            small_project, kind="candidate", ref_type="candidate", ref_id="c1",
            label="Different label",
        )
    small_project.metadata[CREATIVE_WORK_GRAPH_METADATA_KEY] = {
        "schema_version": 999, "nodes": [], "edges": [],
    }
    with pytest.raises(ValueError, match="unsupported creative work graph schema"):
        graph.list_nodes(small_project)


def test_graph_survives_project_archive_round_trip(small_project, tmp_path):
    graph = CreativeWorkGraph()
    small_project.score = _score()
    source = graph.add_node(
        small_project, kind="work", ref_type="project", ref_id="work-archive",
        label="Archive study",
    )
    material = graph.add_node(
        small_project, kind="material", ref_type="asset", ref_id="asset-archive",
        label="Source material",
    )
    graph.link(
        small_project, material["node_id"], source["node_id"],
        relation_type="used_in",
    )
    before_score = small_project.to_score().to_dict()
    destination = small_project.export(tmp_path / "creative-work-graph")
    reopened = ReawarpProject.load(destination)
    assert graph.list_nodes(reopened) == graph.list_nodes(small_project)
    assert graph.list_edges(reopened) == graph.list_edges(small_project)
    assert reopened.to_score().to_dict() == before_score
