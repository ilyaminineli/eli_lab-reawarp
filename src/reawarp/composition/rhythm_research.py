"""Research prototype for rational polymetric rhythm generation.

This module is separate from the production M44 mutation service. It generates
detached Score-native hit events and never edits a live Score.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Sequence

import numpy as np

from reawarp.core.random_streams import derive_seed
from reawarp.mathematics.rhythms import euclidean_rhythm
from reawarp.score.events import MusicalEvent

ALGORITHM_ID = "polymetric_phase_weave"
ALGORITHM_VERSION = 1
MAX_LAYERS = 32
MAX_CYCLES_PER_LAYER = 4096
MAX_EVENT_BUDGET = 100_000


def _as_fraction(
    value: Fraction | int | float | str,
    field_name: str,
    *,
    positive: bool = False,
) -> Fraction:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a rational beat value")
    try:
        result = value if isinstance(value, Fraction) else Fraction(str(value))
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError(
            f"{field_name} must be a rational beat value") from exc
    if positive and result <= 0:
        raise ValueError(f"{field_name} must be positive")
    return result


def _unit_interval(value: float, field_name: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be between zero and one") from exc
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise ValueError(f"{field_name} must be between zero and one")
    return result


def _step_indices(
    values: Sequence[int], field_name: str, steps: int
) -> tuple[int, ...]:
    result = tuple(values)
    if any(isinstance(item, bool) or not isinstance(item, int) for item in result):
        raise ValueError(f"{field_name} must contain integer step indexes")
    if len(result) != len(set(result)):
        raise ValueError(f"{field_name} must not contain duplicate indexes")
    if any(item < 0 or item >= steps for item in result):
        raise ValueError(f"{field_name} indexes must be inside the cycle")
    return tuple(sorted(result))


@dataclass(frozen=True, slots=True)
class PolymetricLayer:
    """One independently cycling rhythmic voice."""

    voice_id: str
    cycle_beats: Fraction | int | float | str
    steps_per_cycle: int
    pulses: int
    phase_beats: Fraction | int | float | str = Fraction(0)
    phase_drift_per_cycle: Fraction | int | float | str = Fraction(0)
    rotation: int = 0
    duration_beats: Fraction | int | float | str = Fraction(1, 8)
    velocity: float = 0.62
    accent_step_indices: tuple[int, ...] = ()
    protected_step_indices: tuple[int, ...] = ()
    accent_boost: float = 0.14
    velocity_jitter: float = 0.0
    dropout_probability: float = 0.0
    ghost_probability: float = 0.0
    ghost_velocity_scale: float = 0.42
    max_ghosts_per_cycle: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.voice_id, str) or not self.voice_id.strip():
            raise ValueError("voice_id cannot be empty")
        if isinstance(self.steps_per_cycle, bool) or not isinstance(
            self.steps_per_cycle, int
        ):
            raise ValueError("steps_per_cycle must be an integer")
        if not 1 <= self.steps_per_cycle <= 256:
            raise ValueError("steps_per_cycle must be between 1 and 256")
        if isinstance(self.pulses, bool) or not isinstance(self.pulses, int):
            raise ValueError("pulses must be an integer")
        if not 0 <= self.pulses <= self.steps_per_cycle:
            raise ValueError("pulses must be between zero and steps_per_cycle")
        if isinstance(self.rotation, bool) or not isinstance(self.rotation, int):
            raise ValueError("rotation must be an integer")
        if isinstance(self.max_ghosts_per_cycle, bool) or not isinstance(
            self.max_ghosts_per_cycle, int
        ):
            raise ValueError("max_ghosts_per_cycle must be an integer")
        if not 0 <= self.max_ghosts_per_cycle <= self.steps_per_cycle - self.pulses:
            raise ValueError("ghost cap must fit the number of resting steps")

        cycle = _as_fraction(self.cycle_beats, "cycle_beats", positive=True)
        phase = _as_fraction(self.phase_beats, "phase_beats")
        drift = _as_fraction(self.phase_drift_per_cycle,
                             "phase_drift_per_cycle")
        duration = _as_fraction(self.duration_beats,
                                "duration_beats", positive=True)
        accent_steps = _step_indices(
            self.accent_step_indices, "accent_step_indices", self.steps_per_cycle
        )
        protected_steps = _step_indices(
            self.protected_step_indices, "protected_step_indices", self.steps_per_cycle
        )
        pattern = euclidean_rhythm(
            self.pulses, self.steps_per_cycle, rotation=self.rotation
        )
        active_steps = {index for index,
                        active in enumerate(pattern) if active}
        if not set(accent_steps).issubset(active_steps):
            raise ValueError(
                "accent_step_indices must identify Euclidean hits")
        if not set(protected_steps).issubset(active_steps):
            raise ValueError(
                "protected_step_indices must identify Euclidean hits")

        object.__setattr__(self, "cycle_beats", cycle)
        object.__setattr__(self, "phase_beats", phase)
        object.__setattr__(self, "phase_drift_per_cycle", drift)
        object.__setattr__(self, "duration_beats", duration)
        object.__setattr__(self, "accent_step_indices", accent_steps)
        object.__setattr__(self, "protected_step_indices", protected_steps)
        object.__setattr__(self, "velocity", _unit_interval(
            self.velocity, "velocity"))
        object.__setattr__(self, "accent_boost", _unit_interval(
            self.accent_boost, "accent_boost"))
        object.__setattr__(
            self, "velocity_jitter", _unit_interval(
                self.velocity_jitter, "velocity_jitter")
        )
        object.__setattr__(
            self,
            "dropout_probability",
            _unit_interval(self.dropout_probability, "dropout_probability"),
        )
        object.__setattr__(
            self, "ghost_probability", _unit_interval(
                self.ghost_probability, "ghost_probability")
        )
        object.__setattr__(
            self,
            "ghost_velocity_scale",
            _unit_interval(self.ghost_velocity_scale, "ghost_velocity_scale"),
        )


@dataclass(frozen=True, slots=True)
class PolymetricLayerDiagnostics:
    voice_id: str
    cycle_count: int
    pulse_events: int
    dropped_pulses: int
    ghost_events: int


@dataclass(frozen=True, slots=True)
class PolymetricWeaveResult:
    """Detached events and exact timing diagnostics from one weave render."""

    events: tuple[MusicalEvent, ...]
    start_beats: Fraction
    end_beats: Fraction
    root_seed: int | str
    alignment_period_beats: Fraction
    layer_diagnostics: tuple[PolymetricLayerDiagnostics, ...]

    @property
    def event_count(self) -> int:
        return len(self.events)

    @property
    def ghost_count(self) -> int:
        return sum(item.ghost_events for item in self.layer_diagnostics)

    @property
    def dropped_count(self) -> int:
        return sum(item.dropped_pulses for item in self.layer_diagnostics)


def _rational_alignment_period(layers: Sequence[PolymetricLayer]) -> Fraction:
    """Return the exact full recurrence period, including phase drift."""
    effective_periods = []
    for item in layers:
        cycles_until_phase_repeat = (
            item.phase_drift_per_cycle / item.cycle_beats
        ).denominator
        effective_periods.append(
            item.cycle_beats * cycles_until_phase_repeat
        )
    numerators = [item.numerator for item in effective_periods]
    denominators = [item.denominator for item in effective_periods]
    return Fraction(math.lcm(*numerators), math.gcd(*denominators))


def build_polymetric_weave(
    start_beats: Fraction | int | float | str,
    end_beats: Fraction | int | float | str,
    layers: Sequence[PolymetricLayer],
    *,
    seed: int | str,
    max_events: int = 16_384,
) -> PolymetricWeaveResult:
    """Generate a bounded, deterministic polymetric overlay.

    Event positions remain exact Fraction beat values. Each voice, cycle and
    grid cell has an independently derived random stream, so adding another
    voice does not perturb existing material. Inputs are never mutated.
    """
    start = _as_fraction(start_beats, "start_beats")
    end = _as_fraction(end_beats, "end_beats")
    if start < 0 or end <= start:
        raise ValueError(
            "the beat window must satisfy 0 <= start_beats < end_beats")
    if isinstance(seed, bool) or not isinstance(seed, (int, str)):
        raise ValueError("seed must be an integer or string")
    if isinstance(seed, str) and not seed.strip():
        raise ValueError("seed cannot be empty")
    if isinstance(max_events, bool) or not isinstance(max_events, int):
        raise ValueError("max_events must be an integer")
    if not 1 <= max_events <= MAX_EVENT_BUDGET:
        raise ValueError(
            f"max_events must be between 1 and {MAX_EVENT_BUDGET}")

    selected_layers = tuple(layers)
    if not selected_layers:
        raise ValueError("at least one polymetric layer is required")
    if len(selected_layers) > MAX_LAYERS:
        raise ValueError(f"no more than {MAX_LAYERS} layers are allowed")
    voice_ids = [item.voice_id for item in selected_layers]
    if len(voice_ids) != len(set(voice_ids)):
        raise ValueError("voice_id values must be unique within a weave")

    span = end - start
    cycle_counts: dict[str, int] = {}
    estimated_events = 0
    patterns: dict[str, tuple[bool, ...]] = {}
    for layer in selected_layers:
        cycle_count = math.ceil(span / layer.cycle_beats)
        if cycle_count > MAX_CYCLES_PER_LAYER:
            raise ValueError(
                f"{layer.voice_id}: cycle count exceeds {MAX_CYCLES_PER_LAYER}"
            )
        cycle_counts[layer.voice_id] = cycle_count
        patterns[layer.voice_id] = tuple(
            euclidean_rhythm(
                layer.pulses, layer.steps_per_cycle, rotation=layer.rotation
            )
        )
        maximum_per_cycle = layer.pulses + (
            layer.max_ghosts_per_cycle if layer.ghost_probability > 0.0 else 0
        )
        estimated_events += cycle_count * maximum_per_cycle
    if estimated_events > max_events:
        raise ValueError(
            f"estimated event budget {estimated_events} exceeds max_events={max_events}"
        )

    generated: list[MusicalEvent] = []
    diagnostics: list[PolymetricLayerDiagnostics] = []
    for layer in selected_layers:
        pattern = patterns[layer.voice_id]
        protected = set(layer.protected_step_indices)
        accents = set(layer.accent_step_indices)
        step_beats = layer.cycle_beats / layer.steps_per_cycle
        pulse_events = 0
        dropped_pulses = 0
        ghost_events = 0

        for cycle_index in range(cycle_counts[layer.voice_id]):
            cycle_start = start + cycle_index * layer.cycle_beats
            phase = (
                layer.phase_beats + cycle_index * layer.phase_drift_per_cycle
            ) % layer.cycle_beats

            ghost_candidates: list[tuple[float, int]] = []
            if layer.ghost_probability > 0.0 and layer.max_ghosts_per_cycle > 0:
                for step_index, active in enumerate(pattern):
                    if active:
                        continue
                    decision_rng = np.random.default_rng(
                        derive_seed(
                            seed,
                            f"{ALGORITHM_ID}:v{ALGORITHM_VERSION}:{layer.voice_id}:"
                            f"cycle:{cycle_index}:step:{step_index}:decision",
                        )
                    )
                    if decision_rng.random() < layer.ghost_probability:
                        ghost_candidates.append(
                            (float(decision_rng.random()), step_index))
            ghost_candidates.sort(key=lambda item: (item[0], item[1]))
            selected_ghosts = {
                step_index
                for _rank, step_index in ghost_candidates[: layer.max_ghosts_per_cycle]
            }

            for step_index, active in enumerate(pattern):
                is_ghost = not active and step_index in selected_ghosts
                if not active and not is_ghost:
                    continue

                if active and step_index not in protected:
                    decision_rng = np.random.default_rng(
                        derive_seed(
                            seed,
                            f"{ALGORITHM_ID}:v{ALGORITHM_VERSION}:{layer.voice_id}:"
                            f"cycle:{cycle_index}:step:{step_index}:dropout",
                        )
                    )
                    if decision_rng.random() < layer.dropout_probability:
                        dropped_pulses += 1
                        continue

                local_onset = (phase + step_index *
                               step_beats) % layer.cycle_beats
                onset = cycle_start + local_onset
                if onset < start or onset >= end:
                    continue
                duration = min(layer.duration_beats, end - onset)
                if duration <= 0:
                    continue

                velocity = layer.velocity
                articulation = "ghost" if is_ghost else "default"
                tags = ["chemistry", "polymetric",
                        "ghost" if is_ghost else "pulse"]
                if active and step_index in accents:
                    velocity = min(1.0, velocity + layer.accent_boost)
                    articulation = "accent"
                if active and step_index in protected:
                    tags.append("anchor")
                    if articulation == "default":
                        articulation = "anchor"
                if is_ghost:
                    velocity *= layer.ghost_velocity_scale

                velocity_rng = np.random.default_rng(
                    derive_seed(
                        seed,
                        f"{ALGORITHM_ID}:v{ALGORITHM_VERSION}:{layer.voice_id}:"
                        f"cycle:{cycle_index}:step:{step_index}:velocity",
                    )
                )
                if layer.velocity_jitter:
                    velocity += float(
                        velocity_rng.uniform(
                            -layer.velocity_jitter, layer.velocity_jitter
                        )
                    )
                velocity = float(np.clip(velocity, 0.0, 1.0))

                identity = (
                    f"{ALGORITHM_ID}:v{ALGORITHM_VERSION}:{seed!s}:"
                    f"{layer.voice_id}:{cycle_index}:{step_index}:{onset}"
                )
                digest = hashlib.blake2s(
                    identity.encode("utf-8"), digest_size=8
                ).hexdigest()
                event_seed = derive_seed(
                    seed,
                    f"{ALGORITHM_ID}:v{ALGORITHM_VERSION}:{layer.voice_id}:"
                    f"cycle:{cycle_index}:step:{step_index}:event",
                )
                generated.append(
                    MusicalEvent(
                        event_id=f"chem-poly-{digest}",
                        voice_id=layer.voice_id,
                        onset_beats=onset,
                        duration_beats=duration,
                        kind="hit",
                        velocity=velocity,
                        articulation=articulation,
                        parameters={
                            "algorithm_id": ALGORITHM_ID,
                            "algorithm_version": ALGORITHM_VERSION,
                            "root_seed": str(seed),
                            "cycle_index": cycle_index,
                            "step_index": step_index,
                            "cycle_beats": str(layer.cycle_beats),
                            "steps_per_cycle": layer.steps_per_cycle,
                            "pulses": layer.pulses,
                            "rotation": layer.rotation,
                            "phase_beats": str(phase),
                            "phase_drift_per_cycle": str(layer.phase_drift_per_cycle),
                            "is_ghost": is_ghost,
                            "is_anchor": step_index in protected,
                        },
                        tags=tuple(tags),
                        seed=event_seed,
                    )
                )
                if is_ghost:
                    ghost_events += 1
                else:
                    pulse_events += 1

        diagnostics.append(
            PolymetricLayerDiagnostics(
                voice_id=layer.voice_id,
                cycle_count=cycle_counts[layer.voice_id],
                pulse_events=pulse_events,
                dropped_pulses=dropped_pulses,
                ghost_events=ghost_events,
            )
        )

    generated.sort(
        key=lambda item: (item.onset_beats, item.voice_id, item.event_id)
    )
    event_ids = [item.event_id for item in generated]
    if len(event_ids) != len(set(event_ids)):
        raise RuntimeError("polymetric weave generated duplicate event IDs")

    return PolymetricWeaveResult(
        events=tuple(generated),
        start_beats=start,
        end_beats=end,
        root_seed=seed,
        alignment_period_beats=_rational_alignment_period(selected_layers),
        layer_diagnostics=tuple(diagnostics),
    )
