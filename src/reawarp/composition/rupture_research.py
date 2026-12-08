"""Research grammar for phrase-scale rhythmic ruptures.

CHEM-03 explores intentional disruption of an established rhythmic identity.
It works on detached Score events, records its exact decisions in a serializable
recipe, and leaves the source Score and audio assets untouched.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Any, Sequence

import numpy as np

from reawarp.core.random_streams import derive_seed
from reawarp.score.events import MusicalEvent

RUPTURE_ALGORITHM_ID = "rhythmic_rupture_grammar"
RUPTURE_ALGORITHM_VERSION = 1
RUPTURE_PROFILES = frozenset(
    {"shatter", "burst_gap", "stutter_return", "collapse"}
)
MAX_RUPTURE_GENERATED_EVENTS = 128


def _fraction(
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


def _fingerprint(payload: Any) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _window_events(
    events: Sequence[MusicalEvent],
    start_beats: Fraction,
    end_beats: Fraction,
) -> tuple[MusicalEvent, ...]:
    return tuple(
        sorted(
            (
                item
                for item in events
                if start_beats <= item.onset_beats < end_beats
            ),
            key=lambda item: (item.onset_beats, item.voice_id, item.event_id),
        )
    )


def _source_fingerprint(
    events: Sequence[MusicalEvent],
    start_beats: Fraction,
    end_beats: Fraction,
) -> str:
    selected = _window_events(events, start_beats, end_beats)
    return _fingerprint([item.to_dict() for item in selected])


def _protected_ids(
    events: Sequence[MusicalEvent],
    explicit_ids: Sequence[str],
    start_beats: Fraction,
    end_beats: Fraction,
) -> tuple[str, ...]:
    in_window = {
        item.event_id
        for item in _window_events(events, start_beats, end_beats)
    }
    requested = {str(item) for item in explicit_ids}
    missing = requested - in_window
    if missing:
        raise ValueError(
            "protected_event_ids must reference events inside the rupture window: "
            + ", ".join(sorted(missing))
        )
    protected = set(requested)
    for event in _window_events(events, start_beats, end_beats):
        if (
            "anchor" in event.tags
            or "protected" in event.tags
            or bool(event.parameters.get("is_anchor", False))
            or bool(event.parameters.get("protected", False))
        ):
            protected.add(event.event_id)
    return tuple(sorted(protected))


def _velocity_curve(name: str, count: int) -> tuple[float, ...]:
    if count < 2:
        raise ValueError("an expansion requires at least two events")
    if name == "decay":
        return tuple(max(0.30, 1.0 - 0.18 * index) for index in range(count))
    if name == "alternating":
        values = (1.0, 0.48, 0.78, 0.36, 0.62)
        return tuple(values[index % len(values)] for index in range(count))
    if name == "swell":
        return tuple(
            0.42 + 0.58 * index / (count - 1)
            for index in range(count)
        )
    if name == "reattack":
        values = (1.0, 0.54, 0.76, 0.42, 0.68, 0.36)
        return tuple(values[index % len(values)] for index in range(count))
    raise ValueError(f"unknown velocity curve: {name}")


def _weighted_offsets(
    weights: Sequence[int],
    total_span: Fraction,
) -> tuple[Fraction, ...]:
    if not weights or any(
        isinstance(item, bool) or not isinstance(item, int) or item < 1
        for item in weights
    ):
        raise ValueError("gap weights must be positive integers")
    total = sum(weights)
    offsets = [Fraction(0)]
    accumulated = 0
    for weight in weights:
        accumulated += weight
        offsets.append(total_span * accumulated / total)
    return tuple(offsets)


@dataclass(frozen=True, slots=True)
class RuptureExpansion:
    """Replace one source event with a bounded burst or ratchet gesture."""

    source_event_id: str
    operation: str
    onset_offsets: tuple[Fraction, ...]
    velocity_scales: tuple[float, ...]

    def __post_init__(self) -> None:
        if not self.source_event_id.strip():
            raise ValueError("source_event_id cannot be empty")
        if self.operation not in {"burst", "ratchet"}:
            raise ValueError("expansion operation must be burst or ratchet")
        offsets = tuple(
            _fraction(item, "onset_offsets") for item in self.onset_offsets
        )
        if len(offsets) < 2 or offsets[0] != 0:
            raise ValueError(
                "expansion offsets must start at zero and contain at least two items")
        if any(item < 0 for item in offsets):
            raise ValueError("expansion offsets cannot be negative")
        if any(right <= left for left, right in zip(offsets, offsets[1:])):
            raise ValueError("expansion offsets must be strictly increasing")
        scales = tuple(float(item) for item in self.velocity_scales)
        if len(scales) != len(offsets):
            raise ValueError("velocity_scales must match onset_offsets")
        if any(not math.isfinite(item) or not 0.0 <= item <= 1.0 for item in scales):
            raise ValueError(
                "velocity scales must be finite values between zero and one")
        object.__setattr__(self, "onset_offsets", offsets)
        object.__setattr__(self, "velocity_scales", scales)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_event_id": self.source_event_id,
            "operation": self.operation,
            "onset_offsets": [str(item) for item in self.onset_offsets],
            "velocity_scales": list(self.velocity_scales),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RuptureExpansion":
        return cls(
            source_event_id=str(data["source_event_id"]),
            operation=str(data["operation"]),
            onset_offsets=tuple(
                _fraction(item, "onset_offsets")
                for item in data["onset_offsets"]
            ),
            velocity_scales=tuple(float(item)
                                  for item in data["velocity_scales"]),
        )


@dataclass(frozen=True, slots=True)
class RuptureRecipe:
    """Serializable, source-bound decisions for one phrase rupture."""

    recipe_id: str
    profile: str
    seed: int | str
    start_beats: Fraction
    end_beats: Fraction
    source_fingerprint: str
    protected_event_ids: tuple[str, ...]
    omitted_event_ids: tuple[str, ...]
    silence_windows: tuple[tuple[Fraction, Fraction], ...]
    expansions: tuple[RuptureExpansion, ...]
    rationale: str
    max_generated_events: int = 32
    algorithm_version: int = RUPTURE_ALGORITHM_VERSION

    def __post_init__(self) -> None:
        if not self.recipe_id.strip():
            raise ValueError("recipe_id cannot be empty")
        if self.profile not in RUPTURE_PROFILES:
            raise ValueError(f"unknown rupture profile: {self.profile}")
        if isinstance(self.seed, bool) or not isinstance(self.seed, (int, str)):
            raise ValueError("seed must be an integer or string")
        if isinstance(self.seed, str) and not self.seed.strip():
            raise ValueError("seed cannot be empty")
        start = _fraction(self.start_beats, "start_beats")
        end = _fraction(self.end_beats, "end_beats")
        if start < 0 or end <= start:
            raise ValueError(
                "rupture window must satisfy 0 <= start_beats < end_beats")
        if not self.source_fingerprint.strip():
            raise ValueError("source_fingerprint cannot be empty")
        if not self.rationale.strip():
            raise ValueError("rationale cannot be empty")
        if self.algorithm_version != RUPTURE_ALGORITHM_VERSION:
            raise ValueError("unsupported rupture algorithm version")
        if isinstance(self.max_generated_events, bool) or not isinstance(
            self.max_generated_events, int
        ):
            raise ValueError("max_generated_events must be an integer")
        if not 1 <= self.max_generated_events <= MAX_RUPTURE_GENERATED_EVENTS:
            raise ValueError(
                f"max_generated_events must be between 1 and "
                f"{MAX_RUPTURE_GENERATED_EVENTS}"
            )

        protected = tuple(str(item) for item in self.protected_event_ids)
        omitted = tuple(str(item) for item in self.omitted_event_ids)
        if len(protected) != len(set(protected)):
            raise ValueError("protected_event_ids must be unique")
        if len(omitted) != len(set(omitted)):
            raise ValueError("omitted_event_ids must be unique")
        if set(protected) & set(omitted):
            raise ValueError("protected events cannot be omitted")

        windows = tuple(
            (
                _fraction(left, "silence window start"),
                _fraction(right, "silence window end"),
            )
            for left, right in self.silence_windows
        )
        for left, right in windows:
            if left < start or right > end or right <= left:
                raise ValueError(
                    "silence windows must be non-empty and inside the rupture window")

        expansions = tuple(self.expansions)
        expansion_ids = [item.source_event_id for item in expansions]
        if len(expansion_ids) != len(set(expansion_ids)):
            raise ValueError("an event can only be expanded once per recipe")
        if set(expansion_ids) & set(omitted):
            raise ValueError("an event cannot be both omitted and expanded")
        if set(expansion_ids) & set(protected):
            raise ValueError("protected events cannot be expanded")
        generated_count = sum(len(item.onset_offsets) for item in expansions)
        if generated_count > self.max_generated_events:
            raise ValueError("recipe exceeds max_generated_events")

        object.__setattr__(self, "start_beats", start)
        object.__setattr__(self, "end_beats", end)
        object.__setattr__(self, "protected_event_ids",
                           tuple(sorted(protected)))
        object.__setattr__(self, "omitted_event_ids", tuple(sorted(omitted)))
        object.__setattr__(self, "silence_windows", windows)
        object.__setattr__(self, "expansions", expansions)

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": "eli_lab_reawarp_rupture_recipe",
            "algorithm_id": RUPTURE_ALGORITHM_ID,
            "algorithm_version": self.algorithm_version,
            "recipe_id": self.recipe_id,
            "profile": self.profile,
            "seed": self.seed,
            "start_beats": str(self.start_beats),
            "end_beats": str(self.end_beats),
            "source_fingerprint": self.source_fingerprint,
            "protected_event_ids": list(self.protected_event_ids),
            "omitted_event_ids": list(self.omitted_event_ids),
            "silence_windows": [
                {"start_beats": str(left), "end_beats": str(right)}
                for left, right in self.silence_windows
            ],
            "expansions": [item.to_dict() for item in self.expansions],
            "rationale": self.rationale,
            "max_generated_events": self.max_generated_events,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RuptureRecipe":
        if data.get("format") != "eli_lab_reawarp_rupture_recipe":
            raise ValueError("unsupported rupture recipe format")
        if data.get("algorithm_id") != RUPTURE_ALGORITHM_ID:
            raise ValueError("unsupported rupture algorithm")
        return cls(
            recipe_id=str(data["recipe_id"]),
            profile=str(data["profile"]),
            seed=data["seed"],
            start_beats=_fraction(data["start_beats"], "start_beats"),
            end_beats=_fraction(data["end_beats"], "end_beats"),
            source_fingerprint=str(data["source_fingerprint"]),
            protected_event_ids=tuple(data.get("protected_event_ids", ())),
            omitted_event_ids=tuple(data.get("omitted_event_ids", ())),
            silence_windows=tuple(
                (
                    _fraction(item["start_beats"], "silence start"),
                    _fraction(item["end_beats"], "silence end"),
                )
                for item in data.get("silence_windows", ())
            ),
            expansions=tuple(
                RuptureExpansion.from_dict(item)
                for item in data.get("expansions", ())
            ),
            rationale=str(data["rationale"]),
            max_generated_events=int(data.get("max_generated_events", 32)),
            algorithm_version=int(data.get("algorithm_version", 0)),
        )


@dataclass(frozen=True, slots=True)
class RuptureResult:
    """Detached output and inspectable source/derived lineage."""

    events: tuple[MusicalEvent, ...]
    recipe: RuptureRecipe
    preserved_event_ids: tuple[str, ...]
    omitted_event_ids: tuple[str, ...]
    derived_event_ids: tuple[str, ...]

    @property
    def event_delta(self) -> int:
        return (
            len(self.derived_event_ids)
            - len(self.omitted_event_ids)
            - len(self.recipe.expansions)
        )


def _choose_source_event(
    candidates: Sequence[MusicalEvent],
    start: Fraction,
    end: Fraction,
    rng: np.random.Generator,
    *,
    relative_start: Fraction,
    relative_end: Fraction,
) -> MusicalEvent:
    span = end - start
    low = start + span * relative_start
    high = start + span * relative_end
    selected = [
        item for item in candidates if low <= item.onset_beats < high
    ]
    if not selected:
        selected = list(candidates)
    index = int(rng.integers(0, len(selected)))
    return selected[index]


def _build_expansion(
    source_event: MusicalEvent,
    *,
    operation: str,
    total_span: Fraction,
    rng: np.random.Generator,
) -> RuptureExpansion:
    if operation == "burst":
        gap_templates = (
            (1, 1, 2),
            (1, 3, 1),
            (2, 1, 1, 2),
            (1, 2, 1, 3),
        )
        curves = ("decay", "alternating", "swell")
    elif operation == "ratchet":
        gap_templates = (
            (1, 2, 1),
            (2, 1, 2),
            (1, 1, 2, 1),
            (3, 1, 2),
        )
        curves = ("reattack", "decay", "alternating")
    else:
        raise ValueError(f"unsupported expansion operation: {operation}")

    weights = gap_templates[int(rng.integers(0, len(gap_templates)))]
    offsets = _weighted_offsets(weights, total_span)
    curve = curves[int(rng.integers(0, len(curves)))]
    return RuptureExpansion(
        source_event_id=source_event.event_id,
        operation=operation,
        onset_offsets=offsets,
        velocity_scales=_velocity_curve(curve, len(offsets)),
    )


def plan_rhythmic_rupture(
    events: Sequence[MusicalEvent],
    start_beats: Fraction | int | float | str,
    end_beats: Fraction | int | float | str,
    *,
    profile: str,
    seed: int | str,
    protected_event_ids: Sequence[str] = (),
    max_generated_events: int = 32,
) -> RuptureRecipe:
    """Plan one phrase-local rupture without editing the source events.

    Profiles are structural gestures rather than density presets:
    shatter breaks a phrase with a burst and a later hole;
    burst_gap places a burst immediately before a deliberate gap;
    stutter_return fractures one event into an uneven ratchet before
    the original rhythmic context reasserts itself;
    collapse progressively removes non-anchor events while retaining
    each voice's final residue.
    """
    start = _fraction(start_beats, "start_beats")
    end = _fraction(end_beats, "end_beats")
    if start < 0 or end <= start:
        raise ValueError(
            "rupture window must satisfy 0 <= start_beats < end_beats")
    if profile not in RUPTURE_PROFILES:
        raise ValueError(f"unknown rupture profile: {profile}")
    if isinstance(seed, bool) or not isinstance(seed, (int, str)):
        raise ValueError("seed must be an integer or string")
    if isinstance(seed, str) and not seed.strip():
        raise ValueError("seed cannot be empty")
    if isinstance(max_generated_events, bool) or not isinstance(
        max_generated_events, int
    ):
        raise ValueError("max_generated_events must be an integer")
    if not 1 <= max_generated_events <= MAX_RUPTURE_GENERATED_EVENTS:
        raise ValueError(
            f"max_generated_events must be between 1 and "
            f"{MAX_RUPTURE_GENERATED_EVENTS}"
        )

    source = tuple(events)
    source_ids = [item.event_id for item in source]
    if len(source_ids) != len(set(source_ids)):
        raise ValueError("source event IDs must be unique")
    window_events = _window_events(source, start, end)
    if not window_events:
        raise ValueError("rupture window contains no source events")

    protected = _protected_ids(
        source, protected_event_ids, start, end
    )
    protected_set = set(protected)
    mutable = [
        item for item in window_events if item.event_id not in protected_set
    ]
    if not mutable:
        raise ValueError("rupture window contains no mutable source events")

    planner_rng = np.random.default_rng(
        derive_seed(
            seed, f"chem03:v{RUPTURE_ALGORITHM_VERSION}:{profile}:planner")
    )
    omitted: set[str] = set()
    expansions: list[RuptureExpansion] = []
    silence_windows: list[tuple[Fraction, Fraction]] = []
    span = end - start

    if profile == "shatter":
        target = _choose_source_event(
            mutable,
            start,
            end,
            planner_rng,
            relative_start=Fraction(0),
            relative_end=Fraction(1, 3),
        )
        burst_span = min(Fraction(3, 4), span / 10)
        expansion = _build_expansion(
            target,
            operation="burst",
            total_span=burst_span,
            rng=planner_rng,
        )
        expansions.append(expansion)
        gap = (start + span * Fraction(1, 2), start + span * Fraction(3, 4))
        silence_windows.append(gap)
        omitted.update(
            item.event_id
            for item in mutable
            if gap[0] <= item.onset_beats < gap[1]
            and item.event_id != target.event_id
        )
        rationale = (
            "Fracture an early phrase gesture into an asymmetric burst, then "
            "remove an unprotected middle-late region while preserving anchors."
        )

    elif profile == "burst_gap":
        target = _choose_source_event(
            mutable,
            start,
            end,
            planner_rng,
            relative_start=Fraction(0),
            relative_end=Fraction(2, 5),
        )
        burst_span = min(Fraction(3, 4), span / 10)
        expansion = _build_expansion(
            target,
            operation="burst",
            total_span=burst_span,
            rng=planner_rng,
        )
        expansions.append(expansion)
        gap_start = min(
            end,
            target.onset_beats + burst_span + max(Fraction(1, 16), span / 32),
        )
        gap_end = min(end, gap_start + span / 5)
        if gap_end > gap_start:
            gap = (gap_start, gap_end)
            silence_windows.append(gap)
            omitted.update(
                item.event_id
                for item in mutable
                if gap_start <= item.onset_beats < gap_end
                and item.event_id != target.event_id
            )
        rationale = (
            "Use a short, irregular break-cell burst as a pickup, followed by "
            "a clearly bounded pocket of negative space."
        )

    elif profile == "stutter_return":
        target = _choose_source_event(
            mutable,
            start,
            end,
            planner_rng,
            relative_start=Fraction(1, 3),
            relative_end=Fraction(2, 3),
        )
        ratchet_span = min(Fraction(1, 2), span / 12)
        expansion = _build_expansion(
            target,
            operation="ratchet",
            total_span=ratchet_span,
            rng=planner_rng,
        )
        expansions.append(expansion)
        gap_start = min(
            end,
            target.onset_beats + ratchet_span +
            max(Fraction(1, 16), span / 48),
        )
        gap_end = min(end, gap_start + span / 8)
        if gap_end > gap_start:
            gap = (gap_start, gap_end)
            silence_windows.append(gap)
            omitted.update(
                item.event_id
                for item in mutable
                if gap_start <= item.onset_beats < gap_end
                and item.event_id != target.event_id
            )
        rationale = (
            "Turn one source hit into an uneven, velocity-shaped ratchet; "
            "make room after it so the established pulse can return distinctly."
        )

    else:  # collapse
        last_onset_by_voice: dict[str, Fraction] = {}
        for item in mutable:
            previous = last_onset_by_voice.get(item.voice_id)
            if previous is None or item.onset_beats > previous:
                last_onset_by_voice[item.voice_id] = item.onset_beats
        terminal_ids = {
            item.event_id
            for item in mutable
            if item.onset_beats == last_onset_by_voice[item.voice_id]
        }
        candidates = [
            item for item in mutable
            if item.onset_beats >= start + span / 2
            and item.event_id not in terminal_ids
        ]
        for item in candidates:
            progress = float(
                (item.onset_beats - (start + span / 2)) / (span / 2))
            probability = 0.20 + 0.68 * max(0.0, min(1.0, progress))
            event_rng = np.random.default_rng(
                derive_seed(
                    seed,
                    f"chem03:v{RUPTURE_ALGORITHM_VERSION}:collapse:{item.event_id}",
                )
            )
            if float(event_rng.random()) < probability:
                omitted.add(item.event_id)
        if candidates and not omitted:
            omitted.add(candidates[-1].event_id)
        silence_windows.append((start + span / 2, end))
        rationale = (
            "Reduce the established surface with an increasing omission rate, "
            "but retain protected anchors and the last residue in each voice."
        )

    generated_count = sum(len(item.onset_offsets) for item in expansions)
    if generated_count > max_generated_events:
        raise ValueError(
            f"rupture plan requires {generated_count} generated events, "
            f"exceeding max_generated_events={max_generated_events}"
        )

    source_digest = _source_fingerprint(source, start, end)
    recipe_id = "chem03-" + _fingerprint(
        {
            "algorithm": RUPTURE_ALGORITHM_ID,
            "version": RUPTURE_ALGORITHM_VERSION,
            "profile": profile,
            "seed": seed,
            "start": str(start),
            "end": str(end),
            "source": source_digest,
            "protected": protected,
            "omitted": sorted(omitted),
            "expansions": [item.to_dict() for item in expansions],
        }
    )[:20]
    return RuptureRecipe(
        recipe_id=recipe_id,
        profile=profile,
        seed=seed,
        start_beats=start,
        end_beats=end,
        source_fingerprint=source_digest,
        protected_event_ids=protected,
        omitted_event_ids=tuple(sorted(omitted)),
        silence_windows=tuple(silence_windows),
        expansions=tuple(expansions),
        rationale=rationale,
        max_generated_events=max_generated_events,
    )


def apply_rhythmic_rupture(
    events: Sequence[MusicalEvent],
    recipe: RuptureRecipe,
) -> RuptureResult:
    """Apply a validated recipe to a detached event sequence.

    The recipe is source-bound. If any event in its target window has changed,
    application fails rather than silently applying stale decisions.
    """
    source = tuple(events)
    source_ids = [item.event_id for item in source]
    if len(source_ids) != len(set(source_ids)):
        raise ValueError("source event IDs must be unique")
    if _source_fingerprint(
        source, recipe.start_beats, recipe.end_beats
    ) != recipe.source_fingerprint:
        raise ValueError(
            "rupture recipe is stale: source fingerprint mismatch")

    by_id = {item.event_id: item for item in source}
    in_window_ids = {
        item.event_id
        for item in _window_events(source, recipe.start_beats, recipe.end_beats)
    }
    protected = set(
        _protected_ids(
            source,
            recipe.protected_event_ids,
            recipe.start_beats,
            recipe.end_beats,
        )
    )
    omitted = set(recipe.omitted_event_ids)
    expansions = {item.source_event_id: item for item in recipe.expansions}

    unknown = (omitted | set(expansions)) - in_window_ids
    if unknown:
        raise ValueError(
            "rupture recipe references missing/out-of-window events: "
            + ", ".join(sorted(unknown))
        )
    if omitted & protected or set(expansions) & protected:
        raise ValueError("rupture recipe attempts to alter protected events")

    generated_total = sum(len(item.onset_offsets)
                          for item in recipe.expansions)
    if generated_total > recipe.max_generated_events:
        raise ValueError("rupture recipe exceeds its generated-event budget")

    generated: list[MusicalEvent] = []
    derived_ids: list[str] = []
    for parent_id, expansion in expansions.items():
        parent = by_id[parent_id]
        offsets = expansion.onset_offsets
        scales = expansion.velocity_scales
        for index, (offset, scale) in enumerate(zip(offsets, scales, strict=True)):
            onset = parent.onset_beats + offset
            if onset < recipe.start_beats or onset >= recipe.end_beats:
                raise ValueError(
                    f"derived event from {parent_id!r} falls outside rupture window"
                )
            next_gap = (
                offsets[index + 1] - offset
                if index + 1 < len(offsets)
                else recipe.end_beats - onset
            )
            duration = min(
                parent.duration_beats,
                next_gap,
                recipe.end_beats - onset,
            )
            identity = (
                f"{recipe.recipe_id}:{parent_id}:{expansion.operation}:"
                f"{index}:{onset}"
            )
            digest = hashlib.blake2s(
                identity.encode("utf-8"), digest_size=8
            ).hexdigest()
            event_id = f"chem-rupture-{digest}"
            if event_id in source_ids or event_id in derived_ids:
                raise ValueError("derived rupture event ID collision")
            parameters = dict(parent.parameters)
            parameters["chem_rupture"] = {
                "algorithm_id": RUPTURE_ALGORITHM_ID,
                "algorithm_version": RUPTURE_ALGORITHM_VERSION,
                "recipe_id": recipe.recipe_id,
                "profile": recipe.profile,
                "operation": expansion.operation,
                "parent_event_id": parent.event_id,
                "repetition_index": index,
                "repetition_count": len(offsets),
                "offset_beats": str(offset),
                "velocity_scale": scale,
            }
            tags = tuple(dict.fromkeys(
                (*parent.tags, "derived", "rupture", expansion.operation)
            ))
            generated.append(
                replace(
                    parent,
                    event_id=event_id,
                    onset_beats=onset,
                    duration_beats=duration,
                    velocity=max(0.0, min(1.0, parent.velocity * scale)),
                    parameters=parameters,
                    tags=tags,
                    source_id=parent.event_id,
                    seed=derive_seed(
                        recipe.seed,
                        f"chem03:{recipe.recipe_id}:{parent.event_id}:{index}",
                    ),
                )
            )
            derived_ids.append(event_id)

    altered_source_ids = omitted | set(expansions)
    preserved = tuple(
        sorted(set(source_ids) - altered_source_ids)
    )
    output = [
        item for item in source
        if item.event_id not in altered_source_ids
    ]
    output.extend(generated)
    output.sort(
        key=lambda item: (item.onset_beats, item.voice_id, item.event_id)
    )
    output_ids = [item.event_id for item in output]
    if len(output_ids) != len(set(output_ids)):
        raise RuntimeError("rupture result contains duplicate event IDs")

    return RuptureResult(
        events=tuple(output),
        recipe=recipe,
        preserved_event_ids=preserved,
        omitted_event_ids=tuple(sorted(omitted)),
        derived_event_ids=tuple(sorted(derived_ids)),
    )


def compose_rhythmic_rupture(
    events: Sequence[MusicalEvent],
    start_beats: Fraction | int | float | str,
    end_beats: Fraction | int | float | str,
    *,
    profile: str,
    seed: int | str,
    protected_event_ids: Sequence[str] = (),
    max_generated_events: int = 32,
) -> RuptureResult:
    """Convenience wrapper: plan and apply one reproducible rupture."""
    recipe = plan_rhythmic_rupture(
        events,
        start_beats,
        end_beats,
        profile=profile,
        seed=seed,
        protected_event_ids=protected_event_ids,
        max_generated_events=max_generated_events,
    )
    return apply_rhythmic_rupture(events, recipe)
