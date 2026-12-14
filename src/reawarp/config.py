"""Validated, serializable generation settings."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from reawarp.composition.patterns import PATTERN_FAMILIES, PATTERN_RELATIONSHIPS
from reawarp.composition.director import STRUCTURES
from reawarp.mathematics.theory import SCALE_STEPS
from reawarp.synthesis.profiles import (
    HAT_PROFILES,
    KICK_PROFILES,
    SNARE_PROFILES,
    melody_profile_catalogue_for_palette,
    SYNTH_PALETTES,
)
from reawarp.transforms.pipeline import BREAK_TRANSFORMS


@dataclass(frozen=True, slots=True)
class GenerationConfig:
    bpm: float = 137.0
    duration: float = 24.0
    structure: str = "evolving"
    composition_flow: str = "mutate"
    pattern_family: str = "asymmetric_7"
    pattern_relationship: str = "shadow"
    pattern_follow_structure: bool = True
    drum_change_intensity: float = 0.82
    drum_part_cycle_bars: int = 2
    composition_energy: float = 0.62
    composition_variation: float = 0.72
    arrangement_density: float = 0.66
    rhythmic_syncopation: float = 0.72
    arrangement_instability: float = 0.62
    melodic_activity: float = 0.72
    melody_register_semitones: int = 0
    tonal_brightness: float = 0.65
    spatial_intent: float = 0.76
    sample_rate: int = 48_000
    seed: int | str = 20261123
    complexity: float = 0.78
    include_melody: bool = True
    include_texture: bool = True
    include_ambience: bool = True
    ambience_level: float = 0.22
    sample_paths: dict[str, str] = field(default_factory=dict)
    sample_metadata: dict[str, dict[str, Any]] = field(default_factory=dict)
    sample_banks: dict[str, tuple[dict[str, Any], ...]
                       ] = field(default_factory=dict)
    drum_sample_automation: str = "automatic"
    kick_profile: str = "auto"
    snare_profile: str = "auto"
    hat_profile: str = "auto"
    melody_profile: str = "auto"
    synth_palette: str = "granular"
    percussion_synthesis: str = "extended"
    percussion_source_mode: str = "hybrid"
    percussion_hybrid_architecture: str = "feature_guided"
    percussion_sample_mix: float = 0.58
    hybrid_transient_ms: float = 28.0
    melody_scale: str = "chromatic"
    melody_root: int = 0
    break_style: str = "auto"
    break_density: float = 0.62
    break_variation: float = 0.58
    break_cycle_bars: int = 2
    break_transforms: tuple[str, ...] = (
        "slice_rearrange",
        "stutter",
        "dropout",
        "reverse",
        "gate",
        "granular",
        "spectral_freeze",
    )
    enable_m44_chemistry: bool = True
    break_slice_count: int = 16
    break_stutter_repeats: int = 4
    break_dropout_probability: float = 0.18
    break_pitch_semitones: float = 0.0
    break_time_stretch: float = 1.0
    break_gate_rate_hz: float = 8.0
    break_gate_duty: float = 0.62
    break_grain_size_ms: float = 80.0
    break_grain_density: float = 1.5
    break_spectral_freeze_position: float = 0.25
    meter_numerator: int = 4
    meter_denominator: int = 4

    def __post_init__(self) -> None:
        if not 60.0 <= float(self.bpm) <= 220.0:
            raise ValueError("bpm must be between 60 and 220")
        if not 5.0 <= float(self.duration) <= 180.0:
            raise ValueError("duration must be between 5 and 180 seconds")
        if not 22_050 <= int(self.sample_rate) <= 192_000:
            raise ValueError("sample_rate must be between 22050 and 192000 Hz")
        if (
            isinstance(self.meter_numerator, bool)
            or not isinstance(self.meter_numerator, int)
            or not 1 <= self.meter_numerator <= 32
        ):
            raise ValueError("meter_numerator must be an integer between 1 and 32")
        if (
            isinstance(self.meter_denominator, bool)
            or not isinstance(self.meter_denominator, int)
            or self.meter_denominator not in {1, 2, 4, 8, 16, 32, 64}
        ):
            raise ValueError("meter_denominator must be a power of two between 1 and 64")
        if self.structure not in STRUCTURES:
            raise ValueError(
                f"unknown composition structure: {self.structure}")
        if self.composition_flow not in {"preset", "mix", "mutate"}:
            raise ValueError("composition_flow must be preset, mix, or mutate")
        if self.pattern_family not in PATTERN_FAMILIES:
            raise ValueError(f"unknown pattern family: {self.pattern_family}")
        if self.pattern_relationship not in PATTERN_RELATIONSHIPS:
            raise ValueError(
                f"unknown pattern relationship: {self.pattern_relationship}"
            )
        if self.synth_palette not in SYNTH_PALETTES:
            raise ValueError("unknown synth palette")
        if self.percussion_synthesis not in {"minimal", "extended", "samples"}:
            raise ValueError(
                "percussion_synthesis must be minimal, extended, or samples"
            )
        if self.percussion_source_mode not in {
            "automatic",
            "synth",
            "sample",
            "hybrid",
        }:
            raise ValueError(
                "percussion_source_mode must be automatic, synth, sample, or hybrid"
            )
        if self.percussion_hybrid_architecture not in {
            "transient_body",
            "layered",
            "feature_guided",
        }:
            raise ValueError(
                "percussion_hybrid_architecture must be transient_body, layered, or feature_guided"
            )
        if self.drum_sample_automation not in {
            "fixed",
            "section",
            "cycle",
            "automatic",
        }:
            raise ValueError(
                "drum_sample_automation must be fixed, section, cycle, or automatic"
            )
        if not 0.0 <= float(self.percussion_sample_mix) <= 1.0:
            raise ValueError("percussion_sample_mix must be between 0 and 1")
        if not 5.0 <= float(self.hybrid_transient_ms) <= 200.0:
            raise ValueError(
                "hybrid_transient_ms must be between 5 and 200 ms")
        if self.melody_scale not in SCALE_STEPS:
            raise ValueError(f"unknown melody scale: {self.melody_scale}")
        if not 0 <= int(self.melody_root) <= 11:
            raise ValueError("melody_root must be a pitch class from 0 to 11")
        if not 0.0 <= float(self.drum_change_intensity) <= 1.0:
            raise ValueError("drum_change_intensity must be between 0 and 1")
        if int(self.drum_part_cycle_bars) not in (1, 2, 4):
            raise ValueError("drum_part_cycle_bars must be 1, 2, or 4")
        if not 0.0 <= float(self.composition_energy) <= 1.0:
            raise ValueError("composition_energy must be between 0 and 1")
        if not 0.0 <= float(self.composition_variation) <= 1.0:
            raise ValueError("composition_variation must be between 0 and 1")
        for name in (
            "arrangement_density",
            "rhythmic_syncopation",
            "arrangement_instability",
            "melodic_activity",
            "tonal_brightness",
            "spatial_intent",
        ):
            if not 0.0 <= float(getattr(self, name)) <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1")
        if not -24 <= int(self.melody_register_semitones) <= 24:
            raise ValueError(
                "melody_register_semitones must be between -24 and 24")
        object.__setattr__(
            self, "melody_register_semitones", int(
                self.melody_register_semitones)
        )
        if not 0.0 <= float(self.complexity) <= 1.0:
            raise ValueError("complexity must be between 0.0 and 1.0")
        allowed_roles = {"kick", "snare", "hat", "break"}
        unknown = set(self.sample_paths) - allowed_roles
        if unknown:
            raise ValueError(
                f"unsupported sample roles: {', '.join(sorted(unknown))}")
        for role, path in self.sample_paths.items():
            if not str(path).strip():
                raise ValueError(f"sample path for {role} cannot be empty")
        unknown_metadata = set(self.sample_metadata) - set(self.sample_paths)
        if unknown_metadata:
            raise ValueError(
                "sample metadata has no matching sample path for: "
                + ", ".join(sorted(unknown_metadata))
            )
        for role, metadata in self.sample_metadata.items():
            if not isinstance(metadata, dict):
                raise ValueError(
                    f"sample metadata for {role} must be a JSON object")

        normalized_banks: dict[str, tuple[dict[str, Any], ...]] = {}
        unknown_banks = set(self.sample_banks) - {"kick", "snare", "hat"}
        if unknown_banks:
            raise ValueError(
                f"unsupported sample-bank roles: {', '.join(sorted(unknown_banks))}"
            )
        for role, entries in self.sample_banks.items():
            normalized_entries: list[dict[str, Any]] = []
            seen_paths: set[str] = set()
            for entry in entries:
                if not isinstance(entry, dict):
                    raise ValueError(
                        f"sample bank entry for {role} must be a JSON object"
                    )
                path = str(entry.get("path", "")).strip()
                if not path:
                    raise ValueError(
                        f"sample bank entry for {role} needs a non-empty path"
                    )
                canonical = str(Path(path).expanduser())
                if canonical in seen_paths:
                    continue
                seen_paths.add(canonical)
                metadata = entry.get("metadata", {})
                features = entry.get("features", {})
                if not isinstance(metadata, dict) or not isinstance(features, dict):
                    raise ValueError(
                        f"sample bank metadata/features for {role} must be JSON objects"
                    )
                normalized_entries.append(
                    {
                        **entry,
                        "path": canonical,
                        "metadata": dict(metadata),
                        "features": dict(features),
                    }
                )
            normalized_banks[role] = tuple(normalized_entries)
        object.__setattr__(self, "sample_banks", normalized_banks)

        if self.kick_profile != "auto" and self.kick_profile not in KICK_PROFILES:
            raise ValueError(f"unknown kick profile: {self.kick_profile}")
        if self.snare_profile != "auto" and self.snare_profile not in SNARE_PROFILES:
            raise ValueError(f"unknown snare profile: {self.snare_profile}")
        if self.hat_profile != "auto" and self.hat_profile not in HAT_PROFILES:
            raise ValueError(f"unknown hi-hat profile: {self.hat_profile}")
        melody_catalogue = melody_profile_catalogue_for_palette(
            self.synth_palette)
        if (
            self.melody_profile != "auto"
            and self.melody_profile not in melody_catalogue
        ):
            # Older saved configurations and randomised presets could pair an
            # extended voice with the subtractive palette. Recover to a valid
            # deterministic automatic choice instead of failing at render time.
            object.__setattr__(self, "melody_profile", "auto")
        if not isinstance(self.enable_m44_chemistry, bool):
            raise ValueError("enable_m44_chemistry must be a boolean")
        if self.break_style not in {
            "auto",
            "broken_funk",
            "half_time",
            "straight",
            "sparse",
        }:
            raise ValueError("unknown break style")
        if not 0.0 <= float(self.break_density) <= 1.0:
            raise ValueError("break_density must be between 0.0 and 1.0")
        if not 0.0 <= float(self.break_variation) <= 1.0:
            raise ValueError("break_variation must be between 0.0 and 1.0")
        if int(self.break_cycle_bars) not in (1, 2, 4):
            raise ValueError("break_cycle_bars must be 1, 2, or 4")
        if not 0.0 <= float(self.ambience_level) <= 1.0:
            raise ValueError("ambience_level must be between 0.0 and 1.0")

        transforms = tuple(self.break_transforms)
        unknown_transforms = set(transforms) - set(BREAK_TRANSFORMS)
        if unknown_transforms:
            raise ValueError(
                f"unsupported break transforms: {', '.join(sorted(unknown_transforms))}"
            )
        object.__setattr__(self, "break_transforms", transforms)
        if not 2 <= int(self.break_slice_count) <= 128:
            raise ValueError("break_slice_count must be between 2 and 128")
        if not 2 <= int(self.break_stutter_repeats) <= 32:
            raise ValueError("break_stutter_repeats must be between 2 and 32")
        if not 0.0 <= float(self.break_dropout_probability) <= 1.0:
            raise ValueError(
                "break_dropout_probability must be between zero and one")
        if not -24.0 <= float(self.break_pitch_semitones) <= 24.0:
            raise ValueError(
                "break_pitch_semitones must be between -24 and 24")
        if not 0.25 <= float(self.break_time_stretch) <= 4.0:
            raise ValueError("break_time_stretch must be between 0.25 and 4.0")
        if not 0.1 <= float(self.break_gate_rate_hz) <= 100.0:
            raise ValueError("break_gate_rate_hz must be between 0.1 and 100")
        if not 0.05 <= float(self.break_gate_duty) <= 1.0:
            raise ValueError("break_gate_duty must be between 0.05 and 1.0")
        if not 5.0 <= float(self.break_grain_size_ms) <= 1000.0:
            raise ValueError(
                "break_grain_size_ms must be between 5 and 1000 ms")
        if not 0.25 <= float(self.break_grain_density) <= 4.0:
            raise ValueError(
                "break_grain_density must be between 0.25 and 4.0")
        if not 0.0 <= float(self.break_spectral_freeze_position) <= 1.0:
            raise ValueError(
                "break_spectral_freeze_position must be between zero and one"
            )

    @property
    def frame_count(self) -> int:
        return int(round(self.duration * self.sample_rate))

    @property
    def beats_per_bar(self) -> float:
        """Bar length in quarter-note beats for the configured meter."""
        return 4.0 * int(self.meter_numerator) / int(self.meter_denominator)

    @property
    def sixteenth_seconds(self) -> float:
        """Duration of one cell in Reawarp's 16-cell-per-bar rhythm grid."""
        return 60.0 / float(self.bpm) * self.beats_per_bar / 16.0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GenerationConfig":
        """Reconstruct a validated configuration from a project record."""
        if not isinstance(data, dict):
            raise ValueError("generation config must be a JSON object")
        known_fields = set(cls.__dataclass_fields__)
        unknown = set(data) - known_fields
        if unknown:
            raise ValueError(
                "unknown generation config fields: " +
                ", ".join(sorted(unknown))
            )
        try:
            return cls(**dict(data))
        except TypeError as exc:
            raise ValueError(f"invalid generation config: {exc}") from exc

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["sample_paths"] = {
            role: str(Path(path)) for role, path in self.sample_paths.items()
        }
        data["sample_banks"] = {
            role: [dict(entry) for entry in entries]
            for role, entries in self.sample_banks.items()
        }
        data["break_transforms"] = list(self.break_transforms)
        return data
