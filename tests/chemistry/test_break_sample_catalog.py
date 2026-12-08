"""Tests for the repository's family-aware bundled break collection."""

from reawarp.samples.catalog import break_family_counts, discover_bundled_breaks


def test_discovery_is_limited_to_breaks_and_sorts_variants_numerically(tmp_path):
    sample_root = tmp_path / "samples"
    files = (
        "Breaks/org_2/org_2_10.wav",
        "Breaks/org_2/org_2_2.wav",
        "Breaks/org_3/org_3_1.wav",
        "kick.wav",
        "Iro/entities/phase_fracture/phase_fracture_01.wav",
    )
    for relative in files:
        path = sample_root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"catalog fixture")

    records = discover_bundled_breaks(sample_root)

    assert [item.relative_path for item in records] == [
        "Breaks/org_2/org_2_2.wav",
        "Breaks/org_2/org_2_10.wav",
        "Breaks/org_3/org_3_1.wav",
    ]
    assert records[0].catalog_metadata() == {
        "collection": "samples/Breaks",
        "family": "org_2",
        "variant": 2,
        "relative_path": "Breaks/org_2/org_2_2.wav",
    }


def test_family_counts_match_the_repository_break_corpus():
    assert break_family_counts() == {
        "org_2": 26,
        "org_3": 19,
        "warp_1": 40,
    }


def test_missing_break_collection_is_an_empty_catalogue(tmp_path):
    assert discover_bundled_breaks(tmp_path / "missing") == []
    assert break_family_counts(tmp_path / "missing") == {}
