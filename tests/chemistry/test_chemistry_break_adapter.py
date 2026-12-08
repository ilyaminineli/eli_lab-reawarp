"""Standalone tests for the chemistry-to-M44 break adapter contract."""

from types import SimpleNamespace

import numpy as np
import pytest

from reawarp.composition.chemistry_adapters import ChemistryBreakGenealogyProvider
from reawarp.composition.break_genealogy import (
    BREAK_GENEALOGY_ALGORITHM_ID,
    BREAK_GENEALOGY_ALGORITHM_VERSION,
)


class _Fragment:
    def __init__(self, fragment_id, start, end):
        self.fragment_id = fragment_id
        self.source_start_frame = start
        self.source_end_frame = end


class _Genealogy:
    def __init__(self, audio, sample_rate):
        self.source_audio = np.asarray(audio, dtype=np.float32).copy()
        self.source_id = "test-break"
        self.source_fingerprint = "a" * 64
        self.sample_rate = sample_rate
        self.frame_count = len(audio)
        self.fragments = tuple(
            _Fragment(f"fragment-{index}", start, end)
            for index, (start, end) in enumerate(((0, 64), (64, 128), (128, 192), (192, 256)))
        )
        self.leaf_fragments = self.fragments

    def manifest(self):
        return {
            "source_id": self.source_id,
            "source_fingerprint": self.source_fingerprint,
            "sample_rate": self.sample_rate,
            "frame_count": self.frame_count,
        }


class _FakeAPI:
    BREAK_GENEALOGY_ALGORITHM_ID = BREAK_GENEALOGY_ALGORITHM_ID
    BREAK_GENEALOGY_ALGORITHM_VERSION = BREAK_GENEALOGY_ALGORITHM_VERSION

    def __init__(self):
        self.calls = []

    def analyze_break_genealogy(self, audio, sample_rate, **kwargs):
        self.calls.append(("analyze", kwargs))
        return _Genealogy(audio, sample_rate)

    def plan_fragment_reassembly(self, genealogy, **kwargs):
        self.calls.append(("plan", kwargs))
        return SimpleNamespace(
            output_frames=256,
            rationale="test reassembly",
            to_dict=lambda: {
                "recipe_id": "test-recipe",
                "mode": kwargs["mode"],
                "seed": kwargs["seed"],
                "output_frames": 256,
            },
        )

    def apply_fragment_reassembly(self, genealogy, recipe, **kwargs):
        self.calls.append(("apply", kwargs))
        lineage = tuple(
            SimpleNamespace(
                placement_index=index,
                fragment_id=f"fragment-{index}",
                ancestry=(f"fragment-{index}", "test-break"),
                source_start_frame=index * 64,
                source_end_frame=(index + 1) * 64,
                output_start_frame=index * 64,
                output_end_frame=(index + 1) * 64,
                gesture="source",
                reverse=bool(index == 2),
                to_dict=lambda index=index: {"fragment_id": f"fragment-{index}"},
            )
            for index in range(4)
        )
        return SimpleNamespace(
            audio=np.asarray(genealogy.source_audio[::-1], dtype=np.float32).copy(),
            recipe=recipe,
            lineage=lineage,
        )


def _spec(**recipe):
    return SimpleNamespace(
        seed=417,
        source_windows=((0, 256),),
        max_output_frames=256,
        recipe=recipe or {"mode": "reverse_call", "output_frames": 256},
    )


def test_break_adapter_maps_research_recipe_and_repeated_fragment_lineage():
    source = np.arange(512, dtype=np.float32).reshape(256, 2) / 512
    before = source.copy()
    research = _FakeAPI()
    provider = ChemistryBreakGenealogyProvider(research_api=research)

    result = provider.reassemble(source, 8_000, _spec())

    assert [item[0] for item in research.calls] == ["analyze", "plan", "apply"]
    assert result.audio.shape == source.shape
    assert result.placements[2].transform == "source:reverse"
    assert result.placements[2].ancestry == ("fragment-2", "test-break")
    assert result.placements[2].placement_id == "placement-0002"
    assert result.diagnostics["research_recipe"]["recipe_id"] == "test-recipe"
    assert np.array_equal(source, before)


def test_break_adapter_rejects_fragment_selection_outside_declared_windows():
    source = np.zeros(256, dtype=np.float32)
    provider = ChemistryBreakGenealogyProvider(_FakeAPI())

    with pytest.raises(ValueError, match="outside allowed source windows"):
        provider.reassemble(
            source,
            8_000,
            _spec(
                mode="reverse_call",
                output_frames=256,
                fragment_ids=["fragment-3"],
            ).__class__(
                seed=417,
                source_windows=((0, 128),),
                max_output_frames=256,
                recipe={
                    "mode": "reverse_call",
                    "output_frames": 256,
                    "fragment_ids": ["fragment-3"],
                },
            ),
        )


def test_break_adapter_rejects_output_budget_before_render():
    source = np.zeros(256, dtype=np.float32)
    provider = ChemistryBreakGenealogyProvider(_FakeAPI())

    with pytest.raises(ValueError, match="output_frames exceeds"):
        provider.reassemble(
            source,
            8_000,
            _spec(mode="reverse_call", output_frames=512),
        )


def test_break_adapter_validates_research_dependency():
    provider = ChemistryBreakGenealogyProvider(
        SimpleNamespace(
            BREAK_GENEALOGY_ALGORITHM_ID="wrong",
            BREAK_GENEALOGY_ALGORITHM_VERSION=1,
        )
    )
    with pytest.raises(RuntimeError, match="research API"):
        provider.validate_research_api()
