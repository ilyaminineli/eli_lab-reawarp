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
    """Create a reproducible, scope-specific variation without changing its source.

    Balanced explores all musical dimensions at moderate bounds. Rhythm changes
    groove and break timing; Texture changes timbre and processing; Structure
    changes formal and melodic organisation. Wild explores all dimensions with
    wider, still validated bounds.

    BPM, duration, sample rate, sample paths/banks/metadata, enabled layers and
    source-switching policy are inherited unchanged from the input config.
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
        else int.from_bytes(
            str(actual_seed).encode("utf-8")[:8].ljust(8, b"\0"),
            "little",
        )
    )
    wild = scope == "wild"
    vary_rhythm = scope in {"balanced", "rhythm", "wild"}
    vary_texture = scope in {"balanced", "texture", "wild"}
    vary_structure = scope in {"balanced", "structure", "wild"}

    def unit(low: float, high: float) -> float:
        return float(rng.uniform(low, high))

    def choose(values):
        values = tuple(values)
        if not values:
            raise ValueError("cannot choose from an empty variation catalogue")
        return values[int(rng.integers(0, len(values)))]

    def choose_transforms(names, minimum: int, maximum: int) -> tuple[str, ...]:
        available = tuple(name for name in BREAK_TRANSFORMS if name in set(names))
        if not available:
            raise ValueError("the break-transform catalogue is missing a scope family")
        count = int(rng.integers(minimum, min(maximum, len(available)) + 1))
        selected = rng.choice(
            np.asarray(available, dtype=object),
            size=count,
            replace=False,
        )
        return tuple(str(item) for item in selected.tolist())

    rhythmic_transforms = {
        "slice_rearrange", "stutter", "dropout", "reverse", "gate",
    }
    textural_transforms = {
        "pitch_shift", "time_stretch", "granular", "spectral_freeze",
    }
    updates: dict[str, object] = {"seed": actual_seed}

    if vary_rhythm:
        updates.update(
            pattern_family=choose(PATTERN_FAMILIES),
            pattern_relationship=choose(PATTERN_RELATIONSHIPS),
            drum_change_intensity=unit(0.25, 0.95) if wild else unit(0.42, 0.86),
            drum_part_cycle_bars=choose((1, 2, 4)),
            arrangement_density=unit(0.22, 0.92) if wild else unit(0.38, 0.78),
            rhythmic_syncopation=unit(0.20, 0.93) if wild else unit(0.35, 0.82),
            break_style=choose(("auto", "broken_funk", "half_time", "straight", "sparse")),
            break_density=unit(0.18, 0.90) if wild else unit(0.30, 0.76),
            break_variation=unit(0.15, 0.90) if wild else unit(0.26, 0.72),
            break_cycle_bars=choose((1, 2, 4)),
            break_slice_count=int(rng.integers(8, 49 if wild else 33)),
            break_stutter_repeats=int(rng.integers(2, 13 if wild else 9)),
            break_dropout_probability=unit(0.04, 0.42) if wild else unit(0.08, 0.34),
            break_gate_rate_hz=unit(2.0, 24.0) if wild else unit(3.0, 18.0),
            break_gate_duty=unit(0.22, 0.86) if wild else unit(0.35, 0.78),
        )
        updates["break_transforms"] = choose_transforms(
            rhythmic_transforms, 2, 5 if wild else 4
        )

    if vary_structure:
        register_range = 12 if wild else 7
        updates.update(
            structure=choose(STRUCTURES),
            composition_flow=choose(("preset", "mix", "mutate")),
            composition_energy=unit(0.20, 0.92) if wild else unit(0.38, 0.82),
            composition_variation=unit(0.15, 0.92) if wild else unit(0.28, 0.72),
            arrangement_instability=unit(0.12, 0.88) if wild else unit(0.22, 0.68),
            melodic_activity=unit(0.20, 0.90) if wild else unit(0.35, 0.76),
            complexity=unit(0.28, 0.95) if wild else unit(0.42, 0.82),
            melody_register_semitones=int(
                np.clip(
                    base.melody_register_semitones
                    + rng.integers(-register_range, register_range + 1),
                    -24,
                    24,
                )
            ),
            melody_scale=choose(SCALE_STEPS),
            melody_root=int(rng.integers(0, 12)),
        )

    if vary_texture:
        palette = choose(SYNTH_PALETTES)
        melody_catalogue = melody_profile_catalogue_for_palette(palette)
        melody_profile = base.melody_profile
        if melody_profile != "auto" and melody_profile not in melody_catalogue:
            melody_profile = "auto"
        if melody_profile == "auto" and rng.random() < 0.48:
            melody_profile = choose(melody_catalogue)

        updates.update(
            synth_palette=palette,
            melody_profile=melody_profile,
            kick_profile=choose(("auto", *KICK_PROFILES)),
            snare_profile=choose(("auto", *SNARE_PROFILES)),
            hat_profile=choose(("auto", *HAT_PROFILES)),
            percussion_synthesis=choose(("extended", "samples")),
            percussion_source_mode=choose(("hybrid", "sample", "automatic")),
            percussion_hybrid_architecture=choose(
                ("transient_body", "layered", "feature_guided")
            ),
            percussion_sample_mix=unit(0.20, 0.85) if wild else unit(0.38, 0.72),
            hybrid_transient_ms=unit(8.0, 140.0) if wild else unit(14.0, 90.0),
            ambience_level=unit(0.04, 0.38) if wild else unit(0.10, 0.30),
            tonal_brightness=unit(0.15, 0.90) if wild else unit(0.30, 0.72),
            spatial_intent=unit(0.20, 0.92) if wild else unit(0.42, 0.82),
            break_pitch_semitones=unit(-12.0, 12.0) if wild else unit(-7.0, 7.0),
            break_time_stretch=unit(0.55, 1.85) if wild else unit(0.65, 1.55),
            break_grain_size_ms=unit(20.0, 450.0) if wild else unit(35.0, 280.0),
            break_grain_density=unit(0.35, 3.5) if wild else unit(0.65, 2.2),
            break_spectral_freeze_position=unit(0.05, 0.95) if wild else unit(0.12, 0.88),
        )
        if scope == "texture":
            updates["break_transforms"] = choose_transforms(
                textural_transforms, 2, 4
            )
        elif scope in {"balanced", "wild"}:
            updates["break_transforms"] = choose_transforms(
                rhythmic_transforms | textural_transforms,
                2 if not wild else 3,
                6 if not wild else 8,
            )

    # Fields not named above intentionally remain inherited from the base:
    # technical clock, selected assets, role banks, enabled layers, break
    # source metadata, sample-switching policy, and specialist user locks.
    return replace(base, **updates)
