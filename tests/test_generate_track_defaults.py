"""Regression coverage for palette-safe and M44-ready Generate Track defaults."""

import json
import math
import warnings
from fractions import Fraction
import struct
import wave

import numpy as np
from PySide6.QtCore import Qt

from reawarp.config import GenerationConfig
from reawarp.composition.chemistry_adapters import register_chemistry_m44_providers
from reawarp.composition.phrases import PhrasePlan, PhraseSpan
from reawarp.composition.rhythm_evolution import (
    RhythmEvolutionRegistry,
    RhythmEvolutionService,
)
from reawarp.core.project import ReawarpProject
from reawarp.core.score_generation import build_score_generation_plan
from reawarp.library.features import analyze_audio_file
from reawarp.library.store import SampleLibrary
from reawarp.samples.catalog import discover_bundled_samples
from reawarp.samples.iro import IROAsset
from reawarp.randomization import random_generation_config
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score
from reawarp.synthesis.profiles import (
    melody_profile_catalogue_for_palette,
)
from reawarp.synthesis.score_samples import (
    _feature_synthesis_parameters,
    _json_safe_value,
    prepare_score_sample_renderers,
)
from reawarp.transforms.break_evolution import (
    BreakEvolutionRegistry,
    BreakEvolutionService,
)
from reawarp.m44_candidate_lifecycle import (
    build_generate_track_chemistry_candidates,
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
    assert all(phrase.start_beats <
               phrase.end_beats for phrase in plan.phrases)
    assert all(set(phrase.event_ids).issubset(event_ids)
               for phrase in plan.phrases)
    assert any(
        role in {"kick", "snare", "hat", "break"}
        for phrase in plan.phrases
        for role in phrase.roles
    )



def test_coherent_randomisation_preserves_enabled_layers_and_limits_extremes():
    base = GenerationConfig(
        include_melody=True, include_texture=True, include_ambience=True,
        break_time_stretch=1.0, break_pitch_semitones=0.0,
    )
    for seed in range(64):
        config = random_generation_config(base, seed=seed)
        assert config.include_melody is True
        assert config.include_texture is True
        assert config.include_ambience is True
        assert 0.65 <= config.break_time_stretch <= 1.55
        assert -7.0 <= config.break_pitch_semitones <= 7.0
        assert 0.08 <= config.break_dropout_probability <= 0.34
        assert 8 <= config.break_slice_count <= 32
        assert 2 <= config.break_stutter_repeats <= 8


def test_randomisation_keeps_sample_assets_and_clock_unchanged():
    base = GenerationConfig(
        bpm=121.5, duration=37.0, sample_rate=44_100,
        sample_paths={"kick": "samples/kick.wav"},
        sample_metadata={"kick": {"pack": "fixture"}},
        sample_banks={"hat": ({"path": "samples/hat.wav"},)}, seed=88,
    )
    for scope in ("balanced", "rhythm", "texture", "structure", "wild"):
        config = random_generation_config(base, seed=1234, scope=scope)
        assert config.bpm == base.bpm
        assert config.duration == base.duration
        assert config.sample_rate == base.sample_rate
        assert config.sample_paths == base.sample_paths
        assert config.sample_metadata == base.sample_metadata
        assert config.sample_banks == base.sample_banks
        assert config.drum_sample_automation == base.drum_sample_automation
        assert config.include_melody == base.include_melody
        assert config.include_texture == base.include_texture
        assert config.include_ambience == base.include_ambience


def test_randomisation_scopes_are_orthogonal_and_seed_reproducible():
    base = GenerationConfig(
        bpm=127.5,
        duration=31.0,
        sample_rate=44_100,
        seed=71,
        include_melody=False,
        include_texture=True,
        include_ambience=False,
        drum_sample_automation="fixed",
    )
    generated = {}
    for scope in ("balanced", "rhythm", "texture", "structure", "wild"):
        first = random_generation_config(base, seed=90210, scope=scope)
        second = random_generation_config(base, seed=90210, scope=scope)
        assert first.to_dict() == second.to_dict()
        assert first.bpm == base.bpm
        assert first.duration == base.duration
        assert first.sample_rate == base.sample_rate
        assert first.include_melody is base.include_melody
        assert first.include_texture is base.include_texture
        assert first.include_ambience is base.include_ambience
        assert first.drum_sample_automation == "fixed"
        generated[scope] = first

    rhythm = generated["rhythm"]
    assert rhythm.structure == base.structure
    assert rhythm.synth_palette == base.synth_palette
    assert rhythm.melody_scale == base.melody_scale
    assert set(rhythm.break_transforms).issubset({
        "slice_rearrange", "stutter", "dropout", "reverse", "gate",
    })

    texture = generated["texture"]
    assert texture.structure == base.structure
    assert texture.pattern_family == base.pattern_family
    assert texture.pattern_relationship == base.pattern_relationship
    assert texture.rhythmic_syncopation == base.rhythmic_syncopation
    assert set(texture.break_transforms).issubset({
        "pitch_shift", "time_stretch", "granular", "spectral_freeze",
    })

    structure = generated["structure"]
    assert structure.pattern_family == base.pattern_family
    assert structure.pattern_relationship == base.pattern_relationship
    assert structure.synth_palette == base.synth_palette
    assert structure.break_transforms == base.break_transforms

    wild = generated["wild"]
    assert 8 <= wild.break_slice_count <= 48
    assert 2 <= wild.break_stutter_repeats <= 12
    assert 0.55 <= wild.break_time_stretch <= 1.85
    assert -12.0 <= wild.break_pitch_semitones <= 12.0


def test_workspace_navigation_routes_keep_all_workspaces_reachable():
    from reawarp.ui.navigation import WorkspaceNavigator
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    groups = [
        ("CREATE", [("Generator", "", 0), ("Variations", "", 5), ("Arrangement", "", 9)]),
        ("EDIT", [("Phrase Workbench", "", 6), ("Rhythm & Rupture", "", 12), ("Attention Map", "", 7)]),
        ("SOUND", [("Break Lab", "", 1), ("Break Listening Lab", "", 11), ("Sound Objects", "", 8), ("Library", "", 4)]),
        ("MIX", [("Stem Mixer", "", 2), ("FX Lab", "", 3)]),
        ("AUTONOMY", [("Performance", "", 10)]),
    ]
    navigator = WorkspaceNavigator(groups)
    assert navigator.workspace_count() == 13
    for index in range(13):
        navigator.select_workspace(index)
        assert navigator.currentItem() is not None
        assert navigator.currentItem().data(0, Qt.ItemDataRole.UserRole) == index


def test_generator_m45_development_uses_existing_material_contract():
    from reawarp.composition.performance import PerformanceBrief
    source = GenerationConfig(bpm=137.0, duration=12.0, seed=441)
    fingerprint = "a" * 64
    brief = PerformanceBrief.from_dict({
        "performance_id": "generator-development-test",
        "title": "Generate Track phrase development",
        "profile": "ORGANIC",
        "seed": source.seed,
        "base_config": source.to_dict(),
        "duration_seconds": source.duration,
        "chaos": 0.24, "density": 0.68, "mutation": 0.38, "space": 0.52,
        "source_mode": "from_material",
        "source_project_fingerprint": fingerprint,
        "output_roles": ("kick", "snare", "hat", "break", "melody", "texture", "ambience"),
        "max_sections": 32, "max_decisions": 128,
    })
    assert brief.source_mode == "from_material"
    assert brief.source_project_fingerprint == fingerprint
    assert brief.profile == "ORGANIC"
    assert brief.max_decisions == 128



def test_generator_advanced_disclosure_covers_deep_setting_groups():
    import inspect
    from reawarp.ui.main_window import MainWindow

    source = inspect.getsource(MainWindow._build_generator_page)
    assert "automation_group" in source
    assert "hybrid_group" in source
    assert "profiles" in source
    assert "groove" in source
    assert "self.generator_advanced_groups" in source


def test_generator_randomisation_feedback_exposes_locked_dimensions(qtbot=None):
    from PySide6.QtWidgets import QApplication
    from reawarp.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    base = GenerationConfig(
        bpm=123.5,
        duration=18.0,
        sample_rate=44_100,
        sample_paths={"kick": "samples/kick.wav"},
        sample_metadata={"kick": {"pack": "fixture"}},
        sample_banks={"kick": ({"path": "samples/kick.wav"},)},
        include_melody=False,
        include_texture=True,
        include_ambience=False,
        drum_sample_automation="fixed",
    )
    window._read_config = lambda *, preserve_break_source=False: base
    window.randomise_scope.setCurrentIndex(
        window.randomise_scope.findData("rhythm")
    )
    window._randomise_all_parameters()

    varied = window._generator_randomised_config
    assert varied is not None
    assert varied.bpm == base.bpm
    assert varied.duration == base.duration
    assert varied.sample_rate == base.sample_rate
    assert varied.sample_paths == base.sample_paths
    assert varied.sample_metadata == base.sample_metadata
    assert varied.sample_banks == base.sample_banks
    assert varied.include_melody is False
    assert varied.include_texture is True
    assert varied.include_ambience is False
    assert varied.drum_sample_automation == "fixed"
    assert "RHYTHM READY" in window.randomisation_feedback.text()
    assert "LOCKED" in window.randomisation_feedback.text()
    assert window.generator_preview_button.isEnabled()
    window.close()


def test_generator_presents_a_continuous_develop_review_accept_arrangement_path():
    from PySide6.QtWidgets import QApplication
    from reawarp.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    assert window.generator_development_start.text() == "DEVELOP CURRENT TRACK"
    assert window.generator_development_review_button.text() == "REVIEW M45"
    assert not window.generator_development_start.isEnabled()
    assert not window.generator_development_review_button.isEnabled()
    assert not window.generator_development_accept.isEnabled()
    assert window.generator_development_accept.text() == (
        "ACCEPT & OPEN ARRANGEMENT  →"
    )
    assert window.open_arrangement_button.text() == "ARRANGEMENT"
    assert not window.open_arrangement_button.isEnabled()
    assert not window.generator_preview_button.isEnabled()

    window._set_workspace(9)
    assert window.workspace_stack.currentWidget() is window.arrangement_page
    window.close()

def _write_pcm16(path, *, sample_rate=22_050, duration_seconds=1.0, frequency=110.0):
    frame_count = int(sample_rate * duration_seconds)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        payload = b"".join(
            struct.pack(
                "<h",
                int(12_000 * math.sin(
                    2.0 * math.pi * frequency * index / sample_rate
                )),
            )
            for index in range(frame_count)
        )
        wav.writeframes(payload)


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


def test_generator_discovers_manifest_role_iro_drum_samples(tmp_path, monkeypatch):
    sample_root = tmp_path / "samples"
    source = sample_root / "Iro" / "experimental-drum-kit-211" / "kit_odd_07.wav"
    source.parent.mkdir(parents=True)
    _write_pcm16(source, frequency=8_800.0)
    asset = IROAsset(
        asset_id="experimental-drum-kit-211:kit_odd_07.wav",
        path=source,
        relative_path="kit_odd_07.wav",
        role="closed_hat",
        family="inharmonic-metal",
        pack="experimental-drum-kit-211",
        articulation="closed",
        available=True,
    )
    monkeypatch.setattr(
        "reawarp.samples.iro.load_drum_assets",
        lambda: [asset],
    )

    samples = discover_bundled_samples(sample_root, role="hat")

    assert len(samples) == 1
    assert samples[0].path == source
    assert samples[0].role == "hat"
    assert "IRO" in samples[0].label
    assert "inharmonic-metal" in samples[0].label


def test_generate_track_prepares_rhythm_candidates_through_m44_and_m28():
    config = GenerationConfig(
        duration=5.0,
        sample_rate=22_050,
        seed=901,
        include_texture=False,
        include_ambience=False,
    )
    source_events = tuple(
        MusicalEvent(
            event_id=f"{role}-{index:02d}",
            voice_id=role,
            onset_beats=Fraction(index, 2),
            duration_beats=Fraction(1, 8),
            kind="hit",
            velocity=0.62,
            tags=("anchor",) if index == 0 else (),
        )
        for role in ("kick", "hat")
        for index in range(6)
    )
    source_score = Score(
        title="Generate Track M44 fixture",
        events=source_events,
    )
    source_score = PhrasePlan(
        phrases=(
            PhraseSpan(
                phrase_id="m28-section-01",
                start_beats=Fraction(0),
                end_beats=Fraction(4),
                function="presentation",
                roles=("kick", "hat"),
                event_ids=tuple(event.event_id for event in source_events),
            ),
        )
    ).attach_to_score(source_score)
    project = ReawarpProject(
        config=config,
        sample_rate=config.sample_rate,
        stems={
            "kick": np.zeros((config.frame_count, 2), dtype=np.float32),
        },
        events=[],
        metadata={},
        score=source_score,
    )

    rhythm_registry = RhythmEvolutionRegistry()
    break_registry = BreakEvolutionRegistry()
    register_chemistry_m44_providers(rhythm_registry, break_registry)
    result = build_generate_track_chemistry_candidates(
        project,
        RhythmEvolutionService(rhythm_registry),
        BreakEvolutionService(break_registry),
    )

    operations = {
        batch.candidates[0].operation
        for batch in result["phrase_batches"]
    }
    assert operations == {"polymetric_phase_weave", "rhythmic_rupture"}
    assert result["selected_phrase_id"] == "m28-section-01"
    assert result["variation_batch"] is None
    assert any(
        "Break genealogy skipped" in warning for warning in result["warnings"])
    assert project.to_score().to_dict() == source_score.to_dict()


def test_short_clip_analysis_is_quiet_and_strict_json_safe(tmp_path):
    source = tmp_path / "short-one-shot.wav"
    _write_pcm16(
        source,
        sample_rate=22_050,
        duration_seconds=1_184 / 22_050,
        frequency=8_400.0,
    )

    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        _info, features = analyze_audio_file(source)

    payload = features.to_dict()
    json.dumps(payload, allow_nan=False)

    assert features.frames == 1_184
    assert features.harmonic_rms is None
    assert features.percussive_rms is None
    assert features.librosa_onset_density is None
    assert not any("n_fft" in str(item.message) for item in captured)


def test_cached_non_finite_sample_features_are_cleaned_before_score_use():
    cached = {
        "harmonic_rms": float("nan"),
        "percussive_rms": float("inf"),
        "crest_factor_db": float("-inf"),
        "spectral_centroid_hz": float("nan"),
        "nested": {"values": [1.0, float("nan")]},
    }

    cleaned = _json_safe_value(cached)
    json.dumps(cleaned, allow_nan=False)
    guidance = _feature_synthesis_parameters("hat", cleaned)

    assert cleaned["harmonic_rms"] is None
    assert cleaned["percussive_rms"] is None
    assert cleaned["crest_factor_db"] is None
    assert cleaned["nested"]["values"] == [1.0, None]
    assert np.isfinite(guidance["synthesis_pitch_ratio"])
    assert np.isfinite(guidance["synthesis_velocity_scale"])


def test_sample_schedule_scrubs_legacy_nan_before_score_construction(tmp_path):
    source = tmp_path / "hat-source.wav"
    _write_pcm16(source, frequency=7_400.0)
    config = GenerationConfig(
        sample_rate=22_050,
        duration=5.0,
        percussion_source_mode="sample",
        drum_sample_automation="fixed",
        sample_banks={
            "hat": (
                {
                    "path": str(source),
                    "features": {
                        "harmonic_rms": float("nan"),
                        "percussive_rms": float("inf"),
                        "spectral_centroid_hz": float("nan"),
                        "spectral_flatness": 0.42,
                        "onset_density_per_second": 8.0,
                    },
                    "metadata": {"legacy_feature_nan": float("nan")},
                },
            ),
        },
    )
    score = Score(
        title="Legacy non-finite sample feature fixture",
        events=(
            MusicalEvent(
                event_id="hat-hit-01",
                voice_id="hat",
                onset_beats=Fraction(0),
                duration_beats=Fraction(1, 8),
                kind="hit",
            ),
        ),
    )

    prepared = prepare_score_sample_renderers(score, config)
    encoded = json.dumps(prepared.score.metadata, allow_nan=False)
    assert encoded
    features = prepared.score.metadata["sample_schedule"]["sources"]["hat"][
        "variants"
    ][0]["features"]
    assert features["harmonic_rms"] is None
    assert features["percussive_rms"] is None
    assert features["spectral_centroid_hz"] is None
