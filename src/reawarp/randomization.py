"""Seeded, reproducible randomisation of Reawarp generator configurations."""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from reawarp import GenerationConfig
from reawarp.composition.director import STRUCTURES
from reawarp.composition.patterns import PATTERN_FAMILIES, PATTERN_RELATIONSHIPS
from reawarp.mathematics.theory import SCALE_STEPS
from reawarp.synthesis.profiles import (
    HAT_PROFILES,
    KICK_PROFILES,
    SNARE_PROFILES,
    SYNTH_PALETTES,
    melody_profile_catalogue_for_palette,
)
from reawarp.transforms.pipeline import BREAK_TRANSFORMS


def random_generation_config(
    base: GenerationConfig,
    *,
    seed: int | str | None = None,
    scope: str = "balanced",
) -> GenerationConfig:
    """Create coherent seeded variations while preserving the musical core.

    balanced explores form/rhythm/tone and bounded break gestures; rhythm
    targets groove; texture targets timbre/source processing; structure
    targets formal relationships; wild expands the search range without
    randomly disabling musical layers.

    The technical clock and selected sample assets are never randomised.
    """
    if not isinstance(base, GenerationConfig):
        raise TypeError("base must be a GenerationConfig")
    scopes = {"balanced", "rhythm", "texture", "structure", "wild"}
    if scope not in scopes:
        raise ValueError(f"scope must be one of {sorted(scopes)}")
    actual_seed = base.seed if seed is None else seed
    rng = np.random.default_rng(
        int(actual_seed)
        if str(actual_seed).lstrip("-+").isdigit()
        else int.from_bytes(str(actual_seed).encode("utf-8")[:8].ljust(8, b"\0"), "little")
    )

    def unit(low: float, high: float) -> float:
        return float(rng.uniform(low, high))

    def choose(values):
        values = tuple(values)
        return values[int(rng.integers(0, len(values)))]

    musical = scope in {"balanced", "rhythm", "structure", "wild"}
    textural = scope in {"balanced", "texture", "wild"}
    if textural:
        palette = choose(SYNTH_PALETTES)
        melody_catalogue = melody_profile_catalogue_for_palette(palette)
        melody_profile = base.melody_profile
        if melody_profile != "auto" and melody_profile not in melody_catalogue:
            melody_profile = "auto"
        if melody_profile == "auto" and rng.random() < 0.48:
            melody_profile = choose(melody_catalogue)
        drum_automation = choose(("section", "cycle", "automatic"))
        kick_profile = choose(("auto", *KICK_PROFILES))
        snare_profile = choose(("auto", *SNARE_PROFILES))
        hat_profile = choose(("auto", *HAT_PROFILES))
        percussion_synthesis = choose(("extended", "samples"))
        source_mode = choose(("hybrid", "sample", "automatic"))
        hybrid_architecture = choose(("transient_body", "layered", "feature_guided"))
        sample_mix, transient_ms = unit(0.38, 0.72), unit(14.0, 90.0)
        ambience_level = unit(0.10, 0.30)
        brightness, space = unit(0.30, 0.72), unit(0.42, 0.82)
        scale, root = choose(SCALE_STEPS), int(rng.integers(0, 12))
        register = int(np.clip(base.melody_register_semitones + rng.integers(-7, 8), -24, 24))
    else:
        palette, melody_profile = base.synth_palette, base.melody_profile
        drum_automation = base.drum_sample_automation
        kick_profile, snare_profile, hat_profile = base.kick_profile, base.snare_profile, base.hat_profile
        percussion_synthesis, source_mode = base.percussion_synthesis, base.percussion_source_mode
        hybrid_architecture = base.percussion_hybrid_architecture
        sample_mix, transient_ms = base.percussion_sample_mix, base.hybrid_transient_ms
        ambience_level, brightness, space = base.ambience_level, base.tonal_brightness, base.spatial_intent
        scale, root, register = base.melody_scale, base.melody_root, base.melody_register_semitones

    if musical:
        pattern_family, relationship = choose(PATTERN_FAMILIES), choose(PATTERN_RELATIONSHIPS)
        drum_intensity, drum_cycle = unit(0.42, 0.86), choose((1, 2, 4))
        energy, variation = unit(0.38, 0.82), unit(0.28, 0.72)
        density, syncopation = unit(0.38, 0.78), unit(0.35, 0.82)
        instability, melodic_activity, complexity = unit(0.22, 0.68), unit(0.35, 0.76), unit(0.42, 0.82)
        structure = choose(STRUCTURES) if scope in {"balanced", "structure", "wild"} else base.structure
        flow = choose(("preset", "mix", "mutate")) if scope != "rhythm" else base.composition_flow
        follow_structure = True
    else:
        pattern_family, relationship = base.pattern_family, base.pattern_relationship
        drum_intensity, drum_cycle = base.drum_change_intensity, base.drum_part_cycle_bars
        energy, variation = base.composition_energy, base.composition_variation
        density, syncopation = base.arrangement_density, base.rhythmic_syncopation
        instability, melodic_activity, complexity = base.arrangement_instability, base.melodic_activity, base.complexity
        structure, flow, follow_structure = base.structure, base.composition_flow, base.pattern_follow_structure

    if scope in {"balanced", "rhythm", "wild"}:
        transform_count = int(rng.integers(2, min(6, len(BREAK_TRANSFORMS)) + 1))
        transforms = tuple(str(x) for x in rng.choice(np.asarray(BREAK_TRANSFORMS, dtype=object), size=transform_count, replace=False).tolist())
        break_style = choose(("auto", "broken_funk", "half_time", "straight", "sparse"))
        break_density, break_variation = unit(0.30, 0.76), unit(0.26, 0.72)
        break_cycle = choose((1, 2, 4))
        slice_count, stutter = int(rng.integers(8, 33)), int(rng.integers(2, 9))
        dropout, pitch, stretch = unit(0.08, 0.34), unit(-7.0, 7.0), unit(0.65, 1.55)
        gate_rate, gate_duty = unit(3.0, 18.0), unit(0.35, 0.78)
        grain_size, grain_density, freeze = unit(35.0, 280.0), unit(0.65, 2.2), unit(0.12, 0.88)
    else:
        transforms, break_style = base.break_transforms, base.break_style
        break_density, break_variation, break_cycle = base.break_density, base.break_variation, base.break_cycle_bars
        slice_count, stutter = base.break_slice_count, base.break_stutter_repeats
        dropout, pitch, stretch = base.break_dropout_probability, base.break_pitch_semitones, base.break_time_stretch
        gate_rate, gate_duty = base.break_gate_rate_hz, base.break_gate_duty
        grain_size, grain_density, freeze = base.break_grain_size_ms, base.break_grain_density, base.break_spectral_freeze_position

    return replace(
        base, seed=actual_seed, structure=structure, composition_flow=flow,
        pattern_family=pattern_family, pattern_relationship=relationship, pattern_follow_structure=follow_structure,
        drum_change_intensity=drum_intensity, drum_part_cycle_bars=drum_cycle,
        composition_energy=energy, composition_variation=variation,
        arrangement_density=density, rhythmic_syncopation=syncopation,
        arrangement_instability=instability, melodic_activity=melodic_activity,
        melody_register_semitones=register, tonal_brightness=brightness, spatial_intent=space, complexity=complexity,
        include_melody=base.include_melody, include_texture=base.include_texture, include_ambience=base.include_ambience,
        ambience_level=ambience_level, drum_sample_automation=drum_automation,
        kick_profile=kick_profile, snare_profile=snare_profile, hat_profile=hat_profile, melody_profile=melody_profile,
        synth_palette=palette, percussion_synthesis=percussion_synthesis, percussion_source_mode=source_mode,
        percussion_hybrid_architecture=hybrid_architecture, percussion_sample_mix=sample_mix, hybrid_transient_ms=transient_ms,
        melody_scale=scale, melody_root=root, break_style=break_style, break_density=break_density,
        break_variation=break_variation, break_cycle_bars=break_cycle, break_transforms=transforms,
        break_slice_count=slice_count, break_stutter_repeats=stutter, break_dropout_probability=dropout,
        break_pitch_semitones=pitch, break_time_stretch=stretch, break_gate_rate_hz=gate_rate,
        break_gate_duty=gate_duty, break_grain_size_ms=grain_size, break_grain_density=grain_density,
        break_spectral_freeze_position=freeze,
    )
