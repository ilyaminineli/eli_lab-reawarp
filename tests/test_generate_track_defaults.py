"""Regression coverage for palette-safe and M44-ready Generate Track defaults."""

from fractions import Fraction
import math
import struct
import wave

import numpy as np

from reawarp.config import GenerationConfig
from reawarp.composition.phrases import PhrasePlan
from reawarp.core.score_generation import build_score_generation_plan
from reawarp.library.store import SampleLibrary
from reawarp.randomization import random_generation_config
from reawarp.synthesis.profiles import (
    melody_profile_catalogue_for_palette,
)


def test_legacy_glass_bell_profile_recovers_for_subtractive_palette():
    config = GenerationConfig(
        synth_palette="subtractive",
        melody_profile="glass_bell",
    )

    assert config.melody_profile == "auto"
    assert config.melody_profile == "auto" or (
        config.melody_profile
        in melody_profile_catalogue_for_palette(config.synth_palette)
    )


def test_random_generation_never_pairs_incompatible_melody_profiles():
    base = GenerationConfig()
    for seed in range(24):
        config = random_generation_config(base, seed=seed)
        catalogue = melody_profile_catalogue_for_palette(config.synth_palette)
        assert config.melody_profile == "auto" or config.melody_profile in catalogue


def test_default_generation_enables_chemistry_and_experimental_layers():
    config = GenerationConfig()

    assert config.enable_m44_chemistry is True
    assert config.synth_palette == "granular"
    assert config.percussion_source_mode == "hybrid"
    assert config.percussion_hybrid_architecture == "feature_guided"
    assert {"slice_rearrange", "stutter", "dropout", "reverse", "gate",
            "granular", "spectral_freeze"}.issubset(set(config.break_transforms))


def test_generated_score_has_m28_phrase_plan_for_chemistry_candidates():
    config = GenerationConfig(
        duration=12.0,
        sample_rate=22_050,
        include_texture=False,
        include_ambience=False,
    )
    generated = build_score_generation_plan(config).score

    plan = PhrasePlan.from_score(generated)
    event_ids = {event.event_id for event in generated.events}

    assert plan.phrases
    assert all(phrase.start_beats < phrase.end_beats for phrase in plan.phrases)
    assert all(set(phrase.event_ids).issubset(event_ids) for phrase in plan.phrases)
    assert any(
        role in {"kick", "snare", "hat", "break"}
        for phrase in plan.phrases
        for role in phrase.roles
    )


def _write_pcm16(path, *, sample_rate=22_050, duration_seconds=1.0, frequency=110.0):
    frame_count = int(sample_rate * duration_seconds)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        for index in range(frame_count):
            value = int(12_000 * math.sin(2.0 * math.pi * frequency * index / sample_rate))
            wav.writeframesraw(struct.pack("<h", value))


def test_sample_corpus_indexer_indexes_unclassified_audio_too(tmp_path):
    samples = tmp_path / "samples"
    samples.mkdir()
    _write_pcm16(samples / "kick.wav", frequency=65.0)
    _write_pcm16(samples / "atmospheric-object.wav", frequency=330.0)

    with SampleLibrary(":memory:") as library:
        report = library.index_sample_corpus(samples)
        indexed = library.search(asset_type="sample", limit=10)

    assert report["discovered"] == 2
    assert report["indexed"] == 2
    assert report["by_role"]["kick"] == 1
    assert report["by_role"]["unclassified"] == 1
    assert {asset.file_name for asset in indexed} == {
        "kick.wav",
        "atmospheric-object.wav",
    }
