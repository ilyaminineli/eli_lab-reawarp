"""HIRO vocal-score interchange and symbolic vocal-event helpers.

HIRO vocal notes live inside Reawarp's canonical Score as ordinary
MusicalEvent records with an explicit vocal domain. They remain editable,
serializable, and MIDI-exportable, but are not sent to an instrument fallback
renderer unless the caller deliberately supplies a renderer for that voice.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from fractions import Fraction
from pathlib import Path
from typing import Any

from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score
from reawarp.score.time import MeterMap, MeterPoint, TempoMap, TempoPoint, as_fraction

HIRO_INTERCHANGE_FORMAT = "eli_lab_musical_score"
HIRO_INTERCHANGE_SCHEMA_VERSION = 1


def is_vocal_event(event: MusicalEvent) -> bool:
    """Return whether an event is explicitly marked as a symbolic vocal event."""
    parameters = event.parameters
    tags = {str(tag).casefold() for tag in event.tags}
    return (
        parameters.get("event_domain") == "vocal"
        and "vocal" in tags
    )


def vocal_events(score: Score, *, voice_id: str | None = None) -> tuple[MusicalEvent, ...]:
    """Return symbolic vocal events, optionally restricted to one vocal voice."""
    if not isinstance(score, Score):
        raise TypeError("score must be a Reawarp Score")
    return tuple(
        event
        for event in score.events
        if is_vocal_event(event) and (voice_id is None or event.voice_id == voice_id)
    )


def vocal_voice_ids(score: Score) -> tuple[str, ...]:
    """Return vocal voice IDs in stable first-event order."""
    return tuple(dict.fromkeys(event.voice_id for event in vocal_events(score)))


def vocal_sections(score: Score) -> tuple[dict[str, Any], ...]:
    """Return HIRO section annotations retained in Score metadata."""
    if not isinstance(score, Score):
        raise TypeError("score must be a Reawarp Score")
    interchange = score.metadata.get("hiro_interchange", {})
    sections = interchange.get("sections", ()) if isinstance(interchange, Mapping) else ()
    return tuple(dict(section) for section in sections if isinstance(section, Mapping))


def _mapping(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} must be an object")
    return value


def _rational(value: Any, label: str) -> Fraction:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a rational number")
    try:
        result = as_fraction(str(value))
    except (TypeError, ValueError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError(f"{label} must be a rational number") from exc
    if result < 0:
        raise ValueError(f"{label} cannot be negative")
    return result


def score_from_hiro_interchange(document: Mapping[str, Any]) -> Score:
    """Import HIRO's versioned score document into Reawarp's canonical Score.

    Exact rational beat values are retained. Japanese lyric/phoneme annotations,
    source indices and section roles remain attached to each vocal event and in
    score metadata. This adapter does not synthesise audio or rewrite lyrics.
    """
    document = _mapping(document, "HIRO interchange document")
    if document.get("format") != HIRO_INTERCHANGE_FORMAT:
        raise ValueError("unsupported HIRO interchange format")
    if document.get("schema_version") != HIRO_INTERCHANGE_SCHEMA_VERSION:
        raise ValueError("unsupported HIRO interchange schema version")

    timebase = _mapping(document.get("timebase"), "timebase")
    if timebase.get("unit") != "quarter_note_beats":
        raise ValueError("HIRO timebase must use quarter_note_beats")
    try:
        source_resolution = int(timebase.get("source_resolution", 0))
    except (TypeError, ValueError) as exc:
        raise ValueError("HIRO source_resolution must be an integer") from exc
    if isinstance(timebase.get("source_resolution"), bool) or not 24 <= source_resolution <= 32_767:
        raise ValueError("HIRO source_resolution must be between 24 and 32767")

    meter = _mapping(timebase.get("meter"), "timebase.meter")
    try:
        numerator = int(meter.get("numerator", 4))
        denominator = int(meter.get("denominator", 4))
    except (TypeError, ValueError) as exc:
        raise ValueError("HIRO meter numerator and denominator must be integers") from exc
    meter_map = MeterMap((MeterPoint(Fraction(0), numerator, denominator),))

    raw_tempo = document.get("tempo_map")
    if not isinstance(raw_tempo, list) or not raw_tempo:
        raise ValueError("HIRO tempo_map must be a non-empty list")
    tempo_points: list[TempoPoint] = []
    for index, raw_point in enumerate(raw_tempo):
        point = _mapping(raw_point, f"tempo_map[{index}]")
        interpolation = str(point.get("interpolation_to_next", "step"))
        tempo_points.append(
            TempoPoint(
                _rational(point.get("at_beats", 0), f"tempo_map[{index}].at_beats"),
                float(point["bpm"]),
                interpolation,
            )
        )
    tempo_map = TempoMap(tuple(tempo_points))

    raw_sections = document.get("sections", [])
    if not isinstance(raw_sections, list):
        raise ValueError("HIRO sections must be a list")
    sections: list[dict[str, Any]] = []
    sections_by_index: dict[int, dict[str, Any]] = {}
    for fallback_index, raw_section in enumerate(raw_sections):
        section = _mapping(raw_section, f"sections[{fallback_index}]")
        try:
            index = int(section.get("index", fallback_index))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"sections[{fallback_index}].index must be an integer") from exc
        if index < 0 or index in sections_by_index:
            raise ValueError("HIRO section indices must be unique non-negative integers")
        start = _rational(section.get("start_beats", 0), f"sections[{fallback_index}].start_beats")
        end = _rational(section.get("end_beats", 0), f"sections[{fallback_index}].end_beats")
        if end < start:
            raise ValueError(f"HIRO section {index} ends before it starts")
        record = {
            "section_id": f"hiro-section-{index:03d}",
            "name": str(section.get("name", f"Section {index + 1}")),
            "start_beats": str(start),
            "end_beats": str(end),
            "index": index,
            "family": str(section.get("family", "main")),
            "role": str(section.get("role", "section")),
        }
        sections.append(record)
        sections_by_index[index] = record
    sections.sort(key=lambda item: (Fraction(item["start_beats"]), item["index"]))

    raw_voices = document.get("voices")
    if not isinstance(raw_voices, list) or not raw_voices:
        raise ValueError("HIRO voices must be a non-empty list")
    voices: list[dict[str, str]] = []
    voice_ids: set[str] = set()
    for index, raw_voice in enumerate(raw_voices):
        voice = _mapping(raw_voice, f"voices[{index}]")
        voice_id = str(voice.get("voice_id", "")).strip()
        if not voice_id or voice_id in voice_ids:
            raise ValueError("HIRO voice IDs must be unique and non-empty")
        voice_ids.add(voice_id)
        voices.append(
            {
                "voice_id": voice_id,
                "role": str(voice.get("role", "lead_vocal")),
                "language": str(voice.get("language", "ja")),
            }
        )

    voices_by_id = {voice["voice_id"]: voice for voice in voices}
    raw_events = document.get("events")
    if not isinstance(raw_events, list):
        raise ValueError("HIRO events must be a list")
    events: list[MusicalEvent] = []
    for index, raw_event in enumerate(raw_events):
        event = _mapping(raw_event, f"events[{index}]")
        if event.get("kind") != "note":
            raise ValueError(f"HIRO event {index} is not a vocal note")
        event_id = str(event.get("event_id", "")).strip()
        voice_id = str(event.get("voice_id", "")).strip()
        if not event_id:
            raise ValueError(f"HIRO event {index} has no event_id")
        if voice_id not in voice_ids:
            raise ValueError(f"HIRO event {event_id!r} references an unknown voice")
        onset = _rational(event.get("onset_beats", 0), f"events[{index}].onset_beats")
        duration = _rational(event.get("duration_beats", 0), f"events[{index}].duration_beats")
        if duration <= 0:
            raise ValueError(f"HIRO event {event_id!r} duration must be positive")
        parameters = dict(_mapping(event.get("parameters", {}), f"events[{index}].parameters"))
        if parameters.get("source_application") not in (None, "hiro-ust"):
            raise ValueError(f"HIRO event {event_id!r} has an unexpected source application")
        parameters["event_domain"] = "vocal"
        parameters["source_application"] = "hiro-ust"
        parameters.setdefault("source_event_id", event_id)
        parameters.setdefault("vocal_role", voices_by_id[voice_id]["role"])
        parameters.setdefault("vocal_language", voices_by_id[voice_id]["language"])

        section_index = parameters.get("section_index")
        if section_index is not None:
            try:
                section_index = int(section_index)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"HIRO event {event_id!r} has invalid section_index") from exc
            section = sections_by_index.get(section_index)
            if section is not None:
                parameters["section_id"] = section["section_id"]
                parameters["section_name"] = section["name"]
                parameters["section_family"] = section["family"]
                parameters["section_role"] = section["role"]

        pitch_value = event.get("pitch")
        if pitch_value is None:
            raise ValueError(f"HIRO event {event_id!r} has no MIDI pitch")
        pitch = float(pitch_value)
        if not 0.0 <= pitch <= 127.0:
            raise ValueError(f"HIRO event {event_id!r} pitch must be between 0 and 127")
        raw_tags = event.get("tags", [])
        if not isinstance(raw_tags, (list, tuple)):
            raise ValueError(f"HIRO event {event_id!r} tags must be a list")
        tags = list(dict.fromkeys([*(str(tag) for tag in raw_tags), "vocal", "hiro-vocal"]))
        phoneme = str(parameters.get("phoneme", ""))
        articulation = str(
            event.get("articulation", "staccato" if phoneme == "っ" else "default")
        )
        events.append(
            MusicalEvent(
                event_id=event_id,
                voice_id=voice_id,
                onset_beats=onset,
                duration_beats=duration,
                kind="note",
                pitch=pitch,
                velocity=float(event.get("velocity", 80 / 127)),
                articulation=articulation,
                parameters=parameters,
                tags=tuple(tags),
                source_id=None if event.get("source_id") is None else str(event["source_id"]),
                seed=None if event.get("seed") is None else int(event["seed"]),
                channel=None if event.get("channel") is None else int(event["channel"]),
                tuning_id=str(event.get("tuning_id", "12tet")),
            )
        )

    metadata = {
        "source_application": "hiro-ust",
        "hiro_interchange": {
            "format": HIRO_INTERCHANGE_FORMAT,
            "schema_version": HIRO_INTERCHANGE_SCHEMA_VERSION,
            "timebase": dict(timebase),
            "key_signature": str(document.get("key_signature", "C")),
            "voices": voices,
            "sections": sections,
            "source_metadata": dict(_mapping(document.get("metadata", {}), "metadata")),
        },
        "vocal_event_count": len(events),
    }
    return Score(
        title=str(document.get("title", "HIRO Vocal Score")),
        ppq=source_resolution,
        tempo_map=tempo_map,
        meter_map=meter_map,
        events=tuple(events),
        metadata=metadata,
    )


def load_hiro_interchange(path: str | Path) -> Score:
    """Load a UTF-8 HIRO interchange JSON file into a Reawarp Score."""
    source = Path(path).expanduser()
    try:
        document = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"could not read HIRO interchange file {source}: {exc}") from exc
    return score_from_hiro_interchange(document)
