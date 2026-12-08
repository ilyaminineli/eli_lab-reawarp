"""Explicit bridge from detached CHEM gestures into canonical Score phrases.

Research generation and audition remain detached. This module is the opt-in
materialisation step that maps selected events into an existing M28 phrase.
"""

from __future__ import annotations

import copy
import hashlib
import json
import secrets
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from fractions import Fraction
from typing import Any, Sequence

from reawarp.composition.phrases import PhrasePlan
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score
from reawarp.score.time import as_fraction

MATERIAL_METADATA_KEY = "reawarp_experimental_material"
MATERIAL_SCHEMA_VERSION = 2
MATERIAL_REVIEW_METADATA_KEY = "reawarp_experimental_material_reviews"
MATERIAL_REVIEW_DECISIONS = frozenset({"keep", "reject", "revise", "defer"})


def _beat(value: Any, name: str, *, positive: bool = False) -> Fraction:
    try:
        result = as_fraction(value)
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError(
            f"{name} must be an exact rational beat value") from exc
    if result < 0 or (positive and result <= 0):
        qualifier = "positive" if positive else "non-negative"
        raise ValueError(f"{name} must be {qualifier}")
    return result


def _json_snapshot(value: Any, name: str) -> Any:
    try:
        return json.loads(
            json.dumps(value, sort_keys=True,
                       ensure_ascii=False, allow_nan=False)
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"{name} must be finite JSON-compatible data") from exc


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
        raise ValueError(
            "the selected gesture contains no audible events in its source window")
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
                tags=tuple(dict.fromkeys(
                    (*event.tags, "experimental_material"))),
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
            dict.fromkeys(
                (*phrase.event_ids, *(item.event_id for item in mapped_events)))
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
        "applied_event_fingerprint": _fingerprint([item.to_dict() for item in mapped_events]),
    }
    metadata = copy.deepcopy(updated_score.metadata)
    material_history = list(metadata.get(MATERIAL_METADATA_KEY, []))
    material_history.append(record)
    metadata[MATERIAL_METADATA_KEY] = material_history[-200:]
    return replace(updated_score, metadata=metadata)


@dataclass(frozen=True, slots=True)
class ExperimentalMaterialReplay:
    """Verified source/output pair reconstructed from a saved gesture recipe."""

    material_id: str
    algorithm_id: str
    algorithm_version: int
    seed: int | str
    mode: str
    target_phrase_id: str
    source_start_beats: Fraction
    source_end_beats: Fraction
    recipe: dict[str, Any]
    before_events: tuple[MusicalEvent, ...]
    after_events: tuple[MusicalEvent, ...]
    selected_events: tuple[MusicalEvent, ...]
    source_events: tuple[MusicalEvent, ...]
    applied_events: tuple[MusicalEvent, ...]
    schema_version: int


def _event_payload(events: Sequence[MusicalEvent]) -> list[dict[str, Any]]:
    return [
        item.to_dict()
        for item in sorted(
            events,
            key=lambda item: (item.onset_beats, item.voice_id, item.event_id),
        )
    ]


def list_experimental_materials(score: Score) -> tuple[dict[str, Any], ...]:
    """Return detached archive records in their original commit order."""
    if not isinstance(score, Score):
        raise TypeError("score must be a Reawarp Score")
    history = score.metadata.get(MATERIAL_METADATA_KEY, [])
    if not isinstance(history, list):
        raise ValueError("experimental material history is malformed")
    records = []
    identifiers = set()
    for raw in history:
        if not isinstance(raw, dict):
            raise ValueError("experimental material record must be an object")
        record = _json_snapshot(raw, "experimental material record")
        identifier = str(record.get("material_id", "")).strip()
        if not identifier or identifier in identifiers:
            raise ValueError(
                "experimental material IDs must be unique and non-empty")
        identifiers.add(identifier)
        records.append(record)
    return tuple(records)


def list_experimental_material_reviews(score: Score) -> tuple[dict[str, Any], ...]:
    """Return append-only composer review decisions in chronological order."""
    if not isinstance(score, Score):
        raise TypeError("score must be a Reawarp Score")
    reviews = score.metadata.get(MATERIAL_REVIEW_METADATA_KEY, [])
    if not isinstance(reviews, list):
        raise ValueError("experimental material review history is malformed")
    return tuple(_json_snapshot(item, "experimental material review") for item in reviews)


def replay_experimental_material(
    score: Score,
    material_id: str,
) -> ExperimentalMaterialReplay:
    """Recreate a saved weave or source-bound rupture and verify its fingerprints.

    This function is read-only. It fails visibly when an algorithm version,
    recipe, source snapshot or saved result no longer matches the archive record.
    """
    records = list_experimental_materials(score)
    record = next(
        (item for item in records if item["material_id"] == str(material_id)),
        None,
    )
    if record is None:
        raise ValueError(f"unknown experimental material: {material_id}")

    schema_version = int(record.get("schema_version", 1))
    if schema_version not in {1, MATERIAL_SCHEMA_VERSION}:
        raise ValueError(
            f"unsupported experimental material schema version: {schema_version}"
        )
    algorithm_id = str(record.get("algorithm_id", ""))
    algorithm_version = int(record.get("algorithm_version", 0))
    seed = record.get("seed")
    mode = str(record.get("mode", ""))
    target_phrase_id = str(record.get("target_phrase_id", ""))
    source_window = record.get("source_window")
    if not isinstance(source_window, dict):
        raise ValueError("saved gesture has no source window")
    start = _beat(source_window.get("start_beats"), "source start")
    end = _beat(source_window.get("end_beats"), "source end", positive=True)
    if end <= start:
        raise ValueError("saved gesture source window is invalid")
    recipe = _json_snapshot(record.get("recipe", {}), "gesture recipe")
    if not isinstance(recipe, dict):
        raise ValueError("saved gesture recipe must be an object")

    source_data = record.get("source_events", [])
    if not isinstance(source_data, list):
        raise ValueError("saved gesture source events must be a list")
    source_events = tuple(MusicalEvent.from_dict(item) for item in source_data)
    actual_source_fingerprint = _fingerprint(
        _event_payload(source_events) if source_events else recipe
    )
    if actual_source_fingerprint != record.get("source_fingerprint"):
        raise ValueError(
            "saved gesture source snapshot/recipe fingerprint mismatch")

    if (
        not target_phrase_id
        or mode not in {"replace", "layer"}
        or isinstance(seed, bool)
        or not isinstance(seed, (int, str))
        or (isinstance(seed, str) and not seed.strip())
    ):
        raise ValueError("saved gesture identity, mode or seed is invalid")

    if algorithm_id == "polymetric_phase_weave":
        from reawarp.composition.rhythm_research import (
            ALGORITHM_VERSION,
            PolymetricLayer,
            build_polymetric_weave,
        )

        if algorithm_version != ALGORITHM_VERSION:
            raise ValueError(
                f"polymetric recipe requires algorithm version {algorithm_version}; "
                f"available version is {ALGORITHM_VERSION}"
            )
        if recipe.get("format") != "eli_lab_reawarp_polymetric_weave_recipe":
            raise ValueError("unsupported polymetric weave recipe format")
        if recipe.get("algorithm_id") != algorithm_id:
            raise ValueError("polymetric recipe algorithm ID mismatch")
        if int(recipe.get("algorithm_version", 0)) != algorithm_version:
            raise ValueError("polymetric recipe version mismatch")
        if recipe.get("seed") != seed:
            raise ValueError(
                "polymetric recipe seed does not match its archive record")
        recipe_start = _beat(recipe.get("start_beats"), "weave start")
        recipe_end = _beat(recipe.get("end_beats"), "weave end", positive=True)
        if (recipe_start, recipe_end) != (start, end):
            raise ValueError(
                "polymetric recipe window does not match its archive record")
        raw_layers = recipe.get("layers")
        if not isinstance(raw_layers, list) or not raw_layers:
            raise ValueError("polymetric recipe has no rhythmic layers")
        layers = tuple(PolymetricLayer(**item) for item in raw_layers)
        budget = int(recipe.get("max_events", 0))
        if budget < 1:
            raise ValueError("polymetric recipe has an invalid event budget")

        from dataclasses import replace as dataclass_replace

        static_layers = tuple(
            dataclass_replace(
                layer,
                phase_drift_per_cycle=Fraction(0),
                dropout_probability=0.0,
                ghost_probability=0.0,
                max_ghosts_per_cycle=0,
            )
            for layer in layers
        )
        before = build_polymetric_weave(
            start, end, static_layers, seed=seed, max_events=budget
        ).events
        after = build_polymetric_weave(
            start, end, layers, seed=seed, max_events=budget
        ).events
        variant = str(recipe.get("variant", ""))
        if variant not in {"before", "after"}:
            raise ValueError(
                "polymetric recipe has an unknown selected variant")
        selected = before if variant == "before" else after

    elif algorithm_id == "rhythmic_rupture_grammar":
        from reawarp.composition.rupture_research import (
            RUPTURE_ALGORITHM_VERSION,
            RuptureRecipe,
            apply_rhythmic_rupture,
        )

        if algorithm_version != RUPTURE_ALGORITHM_VERSION:
            raise ValueError(
                f"rupture recipe requires algorithm version {algorithm_version}; "
                f"available version is {RUPTURE_ALGORITHM_VERSION}"
            )
        recipe_data = recipe.get("rupture_recipe")
        if not isinstance(recipe_data, dict):
            raise ValueError(
                "saved rupture gesture has no serialisable rupture recipe")
        rupture_recipe = RuptureRecipe.from_dict(recipe_data)
        if rupture_recipe.seed != seed:
            raise ValueError(
                "rupture recipe seed does not match its archive record")
        if (rupture_recipe.start_beats, rupture_recipe.end_beats) != (start, end):
            raise ValueError(
                "rupture recipe window does not match its archive record")
        if not source_events:
            raise ValueError(
                "source-bound rupture cannot be replayed without its source snapshot")
        before = source_events
        applied = apply_rhythmic_rupture(source_events, rupture_recipe)
        after = applied.events
        selected = after

    else:
        raise ValueError(
            f"no replay adapter is registered for algorithm: {algorithm_id}")

    if _fingerprint(_event_payload(selected)) != record.get("material_fingerprint"):
        raise ValueError(
            "replayed gesture does not match its saved material fingerprint")

    applied_data = record.get("material_events", [])
    applied_ids = record.get("material_event_ids", [])
    if not isinstance(applied_data, list) or not isinstance(applied_ids, list):
        raise ValueError("saved applied event snapshot is malformed")
    applied_events = tuple(MusicalEvent.from_dict(item)
                           for item in applied_data)
    if [item.event_id for item in applied_events] != applied_ids:
        raise ValueError(
            "saved applied event IDs do not match their event snapshot")
    applied_fingerprint = record.get("applied_event_fingerprint")
    if applied_fingerprint and _fingerprint(
        [item.to_dict() for item in applied_events]
    ) != applied_fingerprint:
        raise ValueError("saved applied event snapshot fingerprint mismatch")

    expected_material_id = _fingerprint(
        {
            "schema_version": schema_version,
            "algorithm_id": algorithm_id,
            "algorithm_version": algorithm_version,
            "seed": seed,
            "recipe": recipe,
            "source_start_beats": str(start),
            "source_end_beats": str(end),
            "source_fingerprint": record["source_fingerprint"],
            "material_fingerprint": record["material_fingerprint"],
            "target_phrase_id": target_phrase_id,
            "mode": mode,
        }
    )[:24]
    if expected_material_id != record["material_id"]:
        raise ValueError("saved gesture record identity fingerprint mismatch")

    target_window = record.get("target_window", {})
    target_start = _beat(target_window.get("start_beats"), "target start")
    target_end = _beat(target_window.get("end_beats"),
                       "target end", positive=True)
    if target_end <= target_start or any(
        item.onset_beats < target_start or item.end_beats > target_end
        for item in applied_events
    ):
        raise ValueError(
            "saved applied events fall outside their target phrase window")

    return ExperimentalMaterialReplay(
        material_id=record["material_id"],
        algorithm_id=algorithm_id,
        algorithm_version=algorithm_version,
        seed=seed,
        mode=mode,
        target_phrase_id=target_phrase_id,
        source_start_beats=start,
        source_end_beats=end,
        recipe=recipe,
        before_events=tuple(before),
        after_events=tuple(after),
        selected_events=tuple(selected),
        source_events=tuple(source_events),
        applied_events=applied_events,
        schema_version=schema_version,
    )


def record_experimental_material_review(
    score: Score,
    material_id: str,
    decision: str,
    notes: str = "",
) -> Score:
    """Append a human-authored review without changing or removing Score events."""
    identifier = str(material_id).strip()
    status = str(decision).strip().lower()
    note = str(notes).strip()
    if status not in MATERIAL_REVIEW_DECISIONS:
        raise ValueError(
            "review decision must be one of: " +
            ", ".join(sorted(MATERIAL_REVIEW_DECISIONS))
        )
    if len(note) > 2_000:
        raise ValueError("review notes cannot exceed 2000 characters")
    records = list_experimental_materials(score)
    if not any(item["material_id"] == identifier for item in records):
        raise ValueError(f"unknown experimental material: {identifier}")
    history = list(list_experimental_material_reviews(score))
    revision = 1 + sum(item.get("material_id") ==
                       identifier for item in history)
    history.append(
        {
            "review_id": "review-" + secrets.token_hex(8),
            "material_id": identifier,
            "revision": revision,
            "decision": status,
            "notes": note,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
    )
    metadata = copy.deepcopy(score.metadata)
    metadata[MATERIAL_REVIEW_METADATA_KEY] = history[-1_000:]
    return replace(score, metadata=metadata)


__all__ = [
    "MATERIAL_METADATA_KEY",
    "MATERIAL_REVIEW_DECISIONS",
    "MATERIAL_REVIEW_METADATA_KEY",
    "MATERIAL_SCHEMA_VERSION",
    "ExperimentalMaterialReplay",
    "apply_experimental_material_to_phrase",
    "list_experimental_material_reviews",
    "list_experimental_materials",
    "record_experimental_material_review",
    "replay_experimental_material",
]
