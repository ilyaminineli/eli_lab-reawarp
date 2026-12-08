"""Explicit bridge from detached CHEM gestures into canonical Score phrases.

Research generation and audition remain detached. This module is the opt-in
materialisation step that maps selected events into an existing M28 phrase.
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import replace
from fractions import Fraction
from typing import Any, Sequence

from reawarp.composition.phrases import PhrasePlan
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score
from reawarp.score.time import as_fraction

MATERIAL_METADATA_KEY = "reawarp_experimental_material"
MATERIAL_SCHEMA_VERSION = 1


def _beat(value: Any, name: str, *, positive: bool = False) -> Fraction:
    try:
        result = as_fraction(value)
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"{name} must be an exact rational beat value") from exc
    if result < 0 or (positive and result <= 0):
        qualifier = "positive" if positive else "non-negative"
        raise ValueError(f"{name} must be {qualifier}")
    return result


def _json_snapshot(value: Any, name: str) -> Any:
    try:
        return json.loads(
            json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be finite JSON-compatible data") from exc


def _fingerprint(value: Any) -> str:
    encoded = json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def apply_experimental_material_to_phrase(
    score: Score,
    phrase_id: str,
    events: Sequence[MusicalEvent],
    *,
    source_start_beats: Any,
    source_end_beats: Any,
    algorithm_id: str,
    algorithm_version: int,
    seed: int | str,
    recipe: dict[str, Any],
    mode: str = "replace",
    source_snapshot_events: Sequence[MusicalEvent] = (),
) -> Score:
    """Materialise a detached gesture inside an existing Score phrase.

    Imported events are deterministically re-keyed and mapped from the source
    window to the target phrase using exact rational beat arithmetic.
    """
    if not isinstance(score, Score):
        raise TypeError("score must be a Reawarp Score")
    phrase_key = str(phrase_id).strip()
    if not phrase_key:
        raise ValueError("target phrase ID cannot be empty")
    if mode not in {"replace", "layer"}:
        raise ValueError("material mode must be 'replace' or 'layer'")
    algorithm = str(algorithm_id).strip()
    if not algorithm:
        raise ValueError("algorithm_id cannot be empty")
    if (
        isinstance(algorithm_version, bool)
        or not isinstance(algorithm_version, int)
        or algorithm_version < 1
    ):
        raise ValueError("algorithm_version must be a positive integer")
    if isinstance(seed, bool) or not isinstance(seed, (int, str)):
        raise ValueError("seed must be an integer or string")
    if isinstance(seed, str) and not seed.strip():
        raise ValueError("seed cannot be empty")

    source_start = _beat(source_start_beats, "source start")
    source_end = _beat(source_end_beats, "source end", positive=True)
    if source_end <= source_start:
        raise ValueError("source end must be greater than source start")

    plan = PhrasePlan.from_score(score)
    phrase = next(
        (item for item in plan.phrases if item.phrase_id == phrase_key), None
    )
    if phrase is None:
        raise ValueError(f"unknown target phrase: {phrase_key}")
    freezes = score.metadata.get("m28_phrase_freezes", {})
    if isinstance(freezes, dict) and phrase_key in freezes:
        raise ValueError(
            "the selected phrase is frozen; restore or branch it before importing material"
        )

    material_events = tuple(
        sorted(
            (
                item for item in events
                if source_start <= item.onset_beats < source_end
                and item.kind not in {"control", "marker"}
            ),
            key=lambda item: (item.onset_beats, item.voice_id, item.event_id),
        )
    )
    if not material_events:
        raise ValueError("the selected gesture contains no audible events in its source window")
    material_ids = [item.event_id for item in material_events]
    if len(material_ids) != len(set(material_ids)):
        raise ValueError("gesture event IDs must be unique")

    snapshots = tuple(
        sorted(
            source_snapshot_events,
            key=lambda item: (item.onset_beats, item.voice_id, item.event_id),
        )
    )
    recipe_snapshot = _json_snapshot(dict(recipe), "gesture recipe")
    source_event_data = [item.to_dict() for item in snapshots]
    material_event_data = [item.to_dict() for item in material_events]
    source_fingerprint = _fingerprint(
        source_event_data if source_event_data else recipe_snapshot
    )
    gesture_payload = {
        "schema_version": MATERIAL_SCHEMA_VERSION,
        "algorithm_id": algorithm,
        "algorithm_version": algorithm_version,
        "seed": seed,
        "recipe": recipe_snapshot,
        "source_start_beats": str(source_start),
        "source_end_beats": str(source_end),
        "source_fingerprint": source_fingerprint,
        "material_fingerprint": _fingerprint(material_event_data),
        "target_phrase_id": phrase_key,
        "mode": mode,
    }
    material_id = _fingerprint(gesture_payload)[:24]

    history = score.metadata.get(MATERIAL_METADATA_KEY, [])
    if not isinstance(history, list):
        raise ValueError("experimental material history is malformed")
    if any(
        isinstance(item, dict) and item.get("material_id") == material_id
        for item in history
    ):
        raise ValueError(
            "this exact gesture has already been applied to the selected phrase"
        )

    scale = phrase.duration_beats / (source_end - source_start)
    mapped_events: list[MusicalEvent] = []
    for index, event in enumerate(material_events):
        local_onset = event.onset_beats - source_start
        clipped_duration = min(
            event.duration_beats,
            max(Fraction(0), source_end - event.onset_beats),
        )
        mapped_events.append(
            replace(
                event,
                event_id=f"chem-{material_id}-{index:04d}",
                onset_beats=phrase.start_beats + local_onset * scale,
                duration_beats=clipped_duration * scale,
                source_id=event.source_id or event.event_id,
                tags=tuple(dict.fromkeys((*event.tags, "experimental_material"))),
            )
        )

    existing_ids = {item.event_id for item in score.events}
    collisions = existing_ids & {item.event_id for item in mapped_events}
    if collisions:
        raise ValueError(
            "deterministic material event ID already exists in this Score: "
            + ", ".join(sorted(collisions))
        )

    if mode == "replace":
        other_phrase_refs = {
            event_id
            for item in plan.phrases
            if item.phrase_id != phrase_key
            for event_id in item.event_ids
        }
        superseded = set(phrase.event_ids) - other_phrase_refs
        retained_events = tuple(
            item for item in score.events if item.event_id not in superseded
        )
        phrase_event_ids = tuple(item.event_id for item in mapped_events)
    else:
        retained_events = tuple(score.events)
        phrase_event_ids = tuple(
            dict.fromkeys((*phrase.event_ids, *(item.event_id for item in mapped_events)))
        )

    updated_phrase = replace(phrase, event_ids=phrase_event_ids)
    updated_phrases = tuple(
        updated_phrase if item.phrase_id == phrase_key else item
        for item in plan.phrases
    )
    updated_score = replace(
        score,
        events=tuple((*retained_events, *mapped_events)),
    )
    updated_score = PhrasePlan(
        phrases=updated_phrases,
        motif_families=plan.motif_families,
    ).attach_to_score(updated_score)

    record = {
        "format": "eli_lab_reawarp_experimental_material",
        "schema_version": MATERIAL_SCHEMA_VERSION,
        "material_id": material_id,
        "algorithm_id": algorithm,
        "algorithm_version": algorithm_version,
        "seed": seed,
        "mode": mode,
        "target_phrase_id": phrase_key,
        "source_window": {
            "start_beats": str(source_start),
            "end_beats": str(source_end),
        },
        "target_window": {
            "start_beats": str(phrase.start_beats),
            "end_beats": str(phrase.end_beats),
        },
        "time_mapping_scale": str(scale),
        "source_fingerprint": source_fingerprint,
        "material_fingerprint": gesture_payload["material_fingerprint"],
        "source_event_ids": [item.event_id for item in snapshots],
        "source_events": source_event_data,
        "recipe": recipe_snapshot,
        "material_event_ids": [item.event_id for item in mapped_events],
        "material_events": [item.to_dict() for item in mapped_events],
    }
    metadata = copy.deepcopy(updated_score.metadata)
    material_history = list(metadata.get(MATERIAL_METADATA_KEY, []))
    material_history.append(record)
    metadata[MATERIAL_METADATA_KEY] = material_history[-200:]
    return replace(updated_score, metadata=metadata)


__all__ = [
    "MATERIAL_METADATA_KEY",
    "MATERIAL_SCHEMA_VERSION",
    "apply_experimental_material_to_phrase",
]
