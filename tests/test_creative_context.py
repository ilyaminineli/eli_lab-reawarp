import pytest

from reawarp.creative_context import CreativeContextService
from reawarp.creative_work_graph import CreativeWorkGraph


def _graph(project):
    graph = CreativeWorkGraph()
    work = graph.add_node(
        project, kind="work", ref_type="project", ref_id="work-1",
        label="Station study",
    )
    material = graph.add_node(
        project, kind="material", ref_type="library_asset", ref_id="asset-1",
        label="Metallic transient", metadata={"role": "kick", "pack": "iro"},
    )
    transformation = graph.add_node(
        project, kind="transformation", ref_type="print", ref_id="print-1",
        label="Granular print",
    )
    candidate = graph.add_node(
        project, kind="candidate", ref_type="phrase_candidate", ref_id="candidate-1",
        label="Phrase variation",
    )
    graph.link(project, material["node_id"], transformation["node_id"],
               relation_type="transformed_into")
    graph.link(project, transformation["node_id"], candidate["node_id"],
               relation_type="used_by")
    graph.link(project, candidate["node_id"], work["node_id"],
               relation_type="belongs_to")
    return graph, work, material, transformation, candidate


def test_search_nodes_is_lexical_filtered_and_preserves_graph_order(small_project):
    _graph(small_project)
    service = CreativeContextService()
    results = service.search_nodes(small_project, "  METALLIC ")
    assert [item["label"] for item in results] == ["Metallic transient"]
    assert service.search_nodes(
        small_project, "iro", kinds={"material"}, ref_type="library_asset"
    )[0]["ref_id"] == "asset-1"
    assert service.search_nodes(small_project, "phrase", kinds={"material"}) == ()


def test_collect_context_respects_direction_and_depth(small_project):
    graph, work, material, transformation, candidate = _graph(small_project)
    service = CreativeContextService()
    outgoing = service.collect_context(
        small_project, material["node_id"], direction="outgoing", depth=2,
    )
    assert [node["node_id"] for node in outgoing["nodes"]] == [
        material["node_id"], transformation["node_id"], candidate["node_id"],
    ]
    assert [edge["relation_type"] for edge in outgoing["edges"]] == [
        "transformed_into", "used_by",
    ]
    incoming = service.collect_context(
        small_project, work["node_id"], direction="incoming", depth=1,
    )
    assert [node["node_id"] for node in incoming["nodes"]] == [
        work["node_id"], candidate["node_id"],
    ]


def test_collect_context_filters_relations_and_bounds_cycles(small_project):
    graph, work, material, transformation, candidate = _graph(small_project)
    graph.link(small_project, candidate["node_id"], material["node_id"],
               relation_type="related_to")
    service = CreativeContextService()
    context = service.collect_context(
        small_project, material["node_id"], direction="both", depth=3,
        relation_types={"related_to"}, max_nodes=2,
    )
    assert [node["node_id"] for node in context["nodes"]] == [
        material["node_id"], candidate["node_id"],
    ]
    assert [edge["relation_type"] for edge in context["edges"]] == ["related_to"]


def test_context_rejects_invalid_inputs_and_returns_detached_read_only_data(small_project):
    _graph(small_project)
    service = CreativeContextService()
    before = dict(small_project.metadata)
    with pytest.raises(ValueError, match="unknown graph node"):
        service.collect_context(small_project, "missing")
    with pytest.raises(ValueError, match="direction"):
        service.collect_context(small_project, "missing", direction="sideways")
    with pytest.raises(ValueError, match="depth"):
        service.collect_context(small_project, "missing", depth=4)
    with pytest.raises(ValueError, match="limit"):
        service.search_nodes(small_project, "asset", limit=0)
    found = service.search_nodes(small_project, "metallic")
    found[0]["metadata"]["tampered"] = True
    assert "tampered" not in service.search_nodes(small_project, "metallic")[0]["metadata"]
    assert small_project.metadata == before
