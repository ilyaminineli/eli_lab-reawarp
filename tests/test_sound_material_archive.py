from __future__ import annotations

import wave

import numpy as np
import pytest

from reawarp.library.store import SampleLibrary


def _write_wav(path, frequency: float):
    samples = (
        np.sin(np.linspace(0, frequency, 4800)) * 12000
    ).astype("<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(48000)
        handle.writeframes(samples.tobytes())
    return path


def _index_pair(library, tmp_path):
    left = library.index_file(_write_wav(tmp_path / "material-a.wav", 12))
    right = library.index_file(_write_wav(tmp_path / "material-b.wav", 18))
    return left, right


def test_material_annotations_keep_human_and_machine_statements_separate(tmp_path):
    database = tmp_path / "library.sqlite3"
    with SampleLibrary(database) as library:
        asset, _ = _index_pair(library, tmp_path)
        human = library.add_material_annotation(
            asset.asset_id,
            author_type="human",
            namespace="character",
            value={"words": ["brittle", "distant"], "note": "feels like a room"},
            author="curator",
        )
        machine = library.add_material_annotation(
            asset.asset_id,
            author_type="machine",
            namespace="descriptor_summary",
            value={"spectral_centroid_hz": 2340.0},
        )
        # A later human interpretation appends a record rather than replacing either.
        revised = library.add_material_annotation(
            asset.asset_id,
            author_type="human",
            namespace="character",
            value="more granular after close listening",
        )

    with SampleLibrary(database) as reopened:
        annotations = reopened.list_material_annotations(asset.asset_id)
        human_only = reopened.list_material_annotations(
            asset.asset_id, author_type="human"
        )

    assert [item.annotation_id for item in annotations] == [
        human.annotation_id, machine.annotation_id, revised.annotation_id
    ]
    assert len(human_only) == 2
    assert annotations[0].value["words"] == ["brittle", "distant"]
    assert annotations[1].author_type == "machine"
    assert annotations[2].value == "more granular after close listening"


@pytest.mark.parametrize("author_type", ["automatic", "", "model"])
def test_material_annotations_reject_unknown_author_type(tmp_path, author_type):
    with SampleLibrary(tmp_path / "library.sqlite3") as library:
        asset, _ = _index_pair(library, tmp_path)
        with pytest.raises(ValueError, match="author_type"):
            library.add_material_annotation(
                asset.asset_id,
                author_type=author_type,
                namespace="character",
                value="metallic",
            )


def test_material_annotations_reject_non_json_values(tmp_path):
    with SampleLibrary(tmp_path / "library.sqlite3") as library:
        asset, _ = _index_pair(library, tmp_path)
        with pytest.raises(ValueError, match="JSON-compatible"):
            library.add_material_annotation(
                asset.asset_id,
                author_type="human",
                namespace="character",
                value={"not_serializable": object()},
            )


def test_material_relationships_are_typed_directional_and_idempotent(tmp_path):
    with SampleLibrary(tmp_path / "library.sqlite3") as library:
        source, derived = _index_pair(library, tmp_path)
        first = library.link_materials(
            source.asset_id,
            derived.asset_id,
            relation_type="derived_from",
            evidence={"operation": "granular_resynthesis", "seed": 42},
        )
        refreshed = library.link_materials(
            source.asset_id,
            derived.asset_id,
            relation_type="derived_from",
            evidence={"operation": "granular_resynthesis", "seed": 43},
        )
        incoming = library.list_material_relationships(
            derived.asset_id, direction="incoming"
        )
        outgoing = library.list_material_relationships(
            source.asset_id, direction="outgoing"
        )
        reverse = library.list_material_relationships(
            source.asset_id, direction="incoming"
        )

    assert first.relationship_id == refreshed.relationship_id
    assert len(incoming) == len(outgoing) == 1
    assert incoming[0]["direction"] == "incoming"
    assert incoming[0]["evidence"]["seed"] == 43
    assert outgoing[0]["direction"] == "outgoing"
    assert reverse == []


def test_material_relationships_reject_self_links_and_missing_assets(tmp_path):
    with SampleLibrary(tmp_path / "library.sqlite3") as library:
        asset, _ = _index_pair(library, tmp_path)
        with pytest.raises(ValueError, match="itself"):
            library.link_materials(
                asset.asset_id, asset.asset_id, relation_type="resembles"
            )
        with pytest.raises(KeyError, match="not found"):
            library.link_materials(
                asset.asset_id, "missing", relation_type="resembles"
            )
