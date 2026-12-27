"""Vocal-locked production sessions joining HIRO scores with Reawarp.

The source vocal score is stored as an immutable JSON snapshot with a canonical
fingerprint. Accompaniment is generated and revised as a separate score, then
merged only for rendering/export. Japanese lyrics, phonemes, note boundaries,
and vocal timing are never passed through Reawarp mutation workflows.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np

from reawarp.config import GenerationConfig
from reawarp.core.engine import ReawarpEngine
from reawarp.core.project import ReawarpProject
from reawarp.core.score_generation import (
    build_score_generation_plan,
    score_to_legacy_project_events,
)
from reawarp.export.wav import read_wav
from reawarp.score.events import MusicalEvent
from reawarp.score.hiro import (
    HIRO_INTERCHANGE_FORMAT,
    is_vocal_event,
    load_hiro_interchange,
    vocal_events,
    vocal_sections,
    vocal_voice_ids,
)
from reawarp.score.model import Score
from reawarp.score.time import as_fraction
from reawarp.synthesis.ambience import render_ambience
from reawarp.synthesis.instruments import render_noise_texture


SESSION_FORMAT = "eli_lab_reawarp_vocal_production"
SESSION_SCHEMA_VERSION = 1
_COUNTERLINE_POLICIES = {"answer_gaps", "support", "off"}
_KEY_ROOTS = {
    "C": 0, "B#": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3,
    "E": 4, "Fb": 4, "E#": 5, "F": 5, "F#": 6, "Gb": 6, "G": 7,
    "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11, "Cb": 11,
}


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        allow_nan=False,
    )


def _fingerprint_vocal_score(score: Score) -> str:
    """Fingerprint vocal events and their full timing/section context."""
    payload = {
        "format": HIRO_INTERCHANGE_FORMAT,
        "title": score.title,
        "ppq": score.ppq,
        "tempo_map": score.tempo_map.to_dict(),
        "meter_map": score.meter_map.to_dict(),
        "events": [event.to_dict() for event in score.events if is_vocal_event(event)],
        "hiro_interchange": score.metadata.get("hiro_interchange", {}),
    }
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def _require_vocal_only_score(score: Score) -> None:
    if not isinstance(score, Score):
        raise TypeError("vocal score must be a Reawarp Score")
    events = vocal_events(score)
    if not events:
        raise ValueError("HIRO score contains no marked vocal note events")
    if len(events) != len(score.events):
        raise ValueError(
            "a vocal production session must start from a vocal-only score; "
            "keep existing accompaniment in a separate Reawarp project"
        )
    if any(event.kind != "note" for event in events):
        raise ValueError("HIRO vocal source may contain note events only")


def _score_end_beats(score: Score) -> Fraction:
    end = max((event.end_beats for event in vocal_events(score)), default=Fraction(0))
    for section in vocal_sections(score):
        end = max(end, as_fraction(str(section.get("end_beats", "0"))))
    if end <= 0:
        raise ValueError("HIRO vocal score has no positive musical duration")
    return end


def _key_context(score: Score) -> tuple[int, str, str]:
    """Return key root, usable scale, and the source of the tonal estimate."""
    interchange = score.metadata.get("hiro_interchange", {})
    key_name = str(
        interchange.get("key_signature", "C")
        if isinstance(interchange, dict) else "C"
    ).strip().replace("♯", "#").replace("♭", "b")
    match = re.match(
        r"^([A-G](?:#|b)?)(?:\s*(major|minor|maj|min|m))?$",
        key_name,
        flags=re.IGNORECASE,
    )
    if match:
        root_name = match.group(1)
        root = _KEY_ROOTS.get(root_name[0].upper() + root_name[1:])
        if root is not None:
            mode = (match.group(2) or "major").casefold()
            scale = "natural_minor" if mode in {"minor", "min", "m"} else "major"
            return root, scale, "HIRO key signature"

    weighted: dict[int, float] = {}
    for event in vocal_events(score):
        pitch = float(event.pitch if event.pitch is not None else 60.0)
        pitch_class = int(round(pitch)) % 12
        weighted[pitch_class] = weighted.get(pitch_class, 0.0) + float(event.duration_beats)
    root = max(weighted, key=lambda item: (weighted[item], -item)) if weighted else 0
    return root, "chromatic", "weighted vocal pitch classes"


def _vocal_profile(score: Score) -> dict[str, Any]:
    events = vocal_events(score)
    pitches = sorted(float(event.pitch) for event in events if event.pitch is not None)
    end = _score_end_beats(score)
    total_note_beats = sum((event.duration_beats for event in events), Fraction(0))
    median_pitch = float(np.median(pitches)) if pitches else 60.0
    root, scale, key_source = _key_context(score)
    return {
        "event_count": len(events),
        "duration_beats": str(end),
        "median_pitch": median_pitch,
        "minimum_pitch": min(pitches) if pitches else median_pitch,
        "maximum_pitch": max(pitches) if pitches else median_pitch,
        "note_density_per_quarter": float(len(events) / float(end)),
        "sounding_coverage": float(min(1.0, total_note_beats / end)),
        "key_root": root,
        "key_scale": scale,
        "key_source": key_source,
        "voice_ids": list(vocal_voice_ids(score)),
    }


def _key_name(root: int) -> str:
    return ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")[
        int(root) % 12
    ]


def _section_for_beat(
    sections: tuple[dict[str, Any], ...], beat: Fraction
) -> dict[str, Any] | None:
    for section in sections:
        start = as_fraction(str(section.get("start_beats", "0")))
        end = as_fraction(str(section.get("end_beats", "0")))
        if start <= beat < end:
            return section
    return sections[-1] if sections and beat >= as_fraction(
        str(sections[-1].get("end_beats", "0"))
    ) else None


def _overlap_ratio(
    start: Fraction, end: Fraction, vocals: tuple[MusicalEvent, ...]
) -> float:
    duration = end - start
    if duration <= 0:
        return 0.0
    overlap = Fraction(0)
    for event in vocals:
        left = max(start, event.onset_beats)
        right = min(end, event.end_beats)
        if right > left:
            overlap += right - left
    return float(min(Fraction(1), overlap / duration))


def _section_envelope(
    score: Score, role: str, frame_count: int, sample_rate: int
) -> np.ndarray:
    """Translate HIRO section labels into a gently moving field-layer envelope."""
    if frame_count <= 0:
        return np.zeros(0, dtype=np.float32)
    sections = vocal_sections(score)
    if not sections:
        envelope = np.ones(frame_count, dtype=np.float32)
    else:
        default_level = 0.62 if role == "ambience" else 0.38
        envelope = np.full(frame_count, default_level, dtype=np.float32)
        for section in sections:
            label = " ".join(
                str(section.get(key, "")) for key in ("name", "family", "role")
            ).casefold()
            if any(token in label for token in ("chorus", "hook", "refrain", "climax")):
                level = 1.0 if role == "ambience" else 0.82
            elif any(token in label for token in ("bridge", "pre-chorus", "build", "uplift")):
                level = 0.82 if role == "ambience" else 0.72
            elif any(token in label for token in ("intro", "outro", "coda", "ending")):
                level = 0.52 if role == "ambience" else 0.26
            elif any(token in label for token in ("silence", "void", "breakdown")):
                level = 0.70 if role == "ambience" else 0.12
            else:
                level = 0.66 if role == "ambience" else 0.42
            start_seconds = score.tempo_map.beat_to_seconds(
                str(section.get("start_beats", "0"))
            )
            end_seconds = score.tempo_map.beat_to_seconds(
                str(section.get("end_beats", "0"))
            )
            start = max(0, min(frame_count, int(round(start_seconds * sample_rate))))
            end = max(start, min(frame_count, int(round(end_seconds * sample_rate))))
            if end <= start:
                continue
            envelope[start:end] = level
            fade = min(int(sample_rate * 0.14), max(0, (end - start) // 3))
            if fade > 1:
                envelope[start:start + fade] *= np.linspace(
                    0.72, 1.0, fade, dtype=np.float32
                )
                envelope[end - fade:end] *= np.linspace(
                    1.0, 0.72, fade, dtype=np.float32
                )
    fade = min(int(sample_rate * 0.8), max(1, frame_count // 4))
    if fade > 1:
        envelope[:fade] *= np.linspace(0.12, 1.0, fade, dtype=np.float32)
        envelope[-fade:] *= np.linspace(1.0, 0.12, fade, dtype=np.float32)
    return np.clip(envelope, 0.0, 1.0).astype(np.float32, copy=False)


def _bass_support_events(
    score: Score, config: GenerationConfig, root: int
) -> tuple[MusicalEvent, ...]:
    """Create a low-register tonal anchor following the source's meter and sections."""
    meter = score.meter_map.at(Fraction(0))
    bar_length = meter.bar_length_beats
    end = _score_end_beats(score)
    sections = vocal_sections(score)
    result: list[MusicalEvent] = []
    bar_index = 0
    cursor = Fraction(0)
    while cursor < end:
        section = _section_for_beat(sections, cursor)
        label = " ".join(
            str(section.get(key, "")) for key in ("name", "family", "role")
        ).casefold() if section else ""
        sparse = any(
            token in label
            for token in ("intro", "outro", "coda", "silence", "void", "breakdown")
        )
        chorus = any(token in label for token in ("chorus", "hook", "refrain", "climax"))
        bridge = "bridge" in label
        tonic = 36 + int(root)
        second_pitch = tonic + (3 if config.melody_scale == "natural_minor" else 4)
        second_pitch = second_pitch if bridge else tonic + 7
        base_velocity = 0.31 if sparse else (0.50 if chorus else 0.40)
        first_duration = min(
            bar_length * Fraction(3, 5), Fraction(7, 4), end - cursor
        )
        parameters = {
            "synthesis_profile": "thin_bass",
            "brightness": 0.24,
            "instability": 0.12,
            "hiro_guided_role": "tonal_anchor",
            "hiro_section_id": section.get("section_id") if section else None,
            "hiro_section_name": section.get("name") if section else None,
            "hiro_section_family": section.get("family") if section else None,
            "hiro_section_role": section.get("role") if section else None,
        }
        result.append(
            MusicalEvent(
                event_id=f"hiro-guided-bass-{bar_index:04d}-root",
                voice_id="bass",
                onset_beats=cursor,
                duration_beats=max(Fraction(1, 8), first_duration),
                kind="note",
                pitch=float(tonic),
                velocity=base_velocity,
                parameters=parameters,
                tags=("accompaniment", "bass", "hiro-guided"),
                source_id="hiro-vocal-harmonic-guide",
            )
        )
        if not sparse and bar_length >= Fraction(5, 2):
            second_onset = cursor + bar_length / 2
            if second_onset < min(end, cursor + bar_length):
                second_parameters = dict(parameters)
                second_parameters["hiro_guided_role"] = "harmonic_response"
                result.append(
                    MusicalEvent(
                        event_id=f"hiro-guided-bass-{bar_index:04d}-response",
                        voice_id="bass",
                        onset_beats=second_onset,
                        duration_beats=min(Fraction(3, 4), end - second_onset),
                        kind="note",
                        pitch=float(second_pitch),
                        velocity=base_velocity * (0.72 if chorus else 0.58),
                        parameters=second_parameters,
                        tags=("accompaniment", "bass", "hiro-guided"),
                        source_id="hiro-vocal-harmonic-guide",
                    )
                )
        cursor += bar_length
        bar_index += 1
    return tuple(result)


def _adapt_accompaniment(
    accompaniment: Score,
    vocal_score: Score,
    *,
    counterline_policy: str,
    root: int,
    config: GenerationConfig,
) -> Score:
    vocals = vocal_events(vocal_score)
    sections = vocal_sections(vocal_score)
    shaped: list[MusicalEvent] = []
    for event in accompaniment.events:
        if is_vocal_event(event):
            raise ValueError("Reawarp accompaniment generation returned a vocal event")
        parameters = dict(event.parameters)
        overlap = 0.0
        if event.voice_id == "melody" and counterline_policy == "off":
            continue
        if event.voice_id == "melody":
            overlap = _overlap_ratio(event.onset_beats, event.end_beats, vocals)
            parameters["hiro_vocal_overlap_ratio"] = overlap
            parameters["hiro_counterline_policy"] = counterline_policy
            if counterline_policy == "answer_gaps" and overlap > 0.08:
                continue
        if event.voice_id == "melody" and counterline_policy == "support":
            event = replace(
                event,
                velocity=event.velocity * max(0.30, 1.0 - 0.66 * overlap),
            )
        section = _section_for_beat(sections, event.onset_beats)
        if section is not None:
            parameters.update(
                {
                    "hiro_section_id": section.get("section_id"),
                    "hiro_section_name": section.get("name"),
                    "hiro_section_family": section.get("family"),
                    "hiro_section_role": section.get("role"),
                }
            )
        shaped.append(replace(event, parameters=parameters))

    shaped.extend(_bass_support_events(vocal_score, config, root))
    metadata = dict(accompaniment.metadata)
    metadata["vocal_guidance"] = {
        "source": "HIRO vocal score",
        "counterline_policy": counterline_policy,
        "bass_strategy": "section-aware tonic/fifth response in quarter-note time",
        "key_root": root,
        "key_name": _key_name(root),
        "source_section_count": len(sections),
        "source_vocal_fingerprint": _fingerprint_vocal_score(vocal_score),
    }
    metadata["render_stems"] = list(
        dict.fromkeys([*metadata.get("render_stems", []), "bass"])
    )
    return replace(accompaniment, events=tuple(shaped), metadata=metadata)


@dataclass(frozen=True, slots=True)
class VocalProductionSession:
    """Persistable HIRO source plus detachable Reawarp accompaniment candidate."""

    vocal_score_json: str
    vocal_fingerprint: str
    accompaniment_score_json: str | None = None
    generation_config_json: str | None = None
    counterline_policy: str = "answer_gaps"
    metadata_json: str = "{}"
    schema_version: int = SESSION_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != SESSION_SCHEMA_VERSION:
            raise ValueError("unsupported vocal production session schema")
        try:
            score = Score.from_dict(json.loads(self.vocal_score_json))
            metadata = json.loads(self.metadata_json)
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            raise ValueError(f"invalid vocal production session data: {exc}") from exc
        _require_vocal_only_score(score)
        if _fingerprint_vocal_score(score) != self.vocal_fingerprint:
            raise ValueError("HIRO vocal source fingerprint mismatch")
        if not isinstance(metadata, dict):
            raise ValueError("session metadata must be a JSON object")
        if self.counterline_policy not in _COUNTERLINE_POLICIES:
            raise ValueError("counterline_policy must be answer_gaps, support, or off")
        if self.accompaniment_score_json is not None:
            try:
                accompaniment = Score.from_dict(json.loads(self.accompaniment_score_json))
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                raise ValueError(f"invalid accompaniment score: {exc}") from exc
            if any(is_vocal_event(event) for event in accompaniment.events):
                raise ValueError("accompaniment score cannot contain vocal events")
            guidance = accompaniment.metadata.get("vocal_guidance", {})
            if (
                isinstance(guidance, dict)
                and guidance.get("source_vocal_fingerprint") != self.vocal_fingerprint
            ):
                raise ValueError(
                    "accompaniment was generated for a different HIRO vocal source"
                )
        if self.generation_config_json is not None:
            try:
                GenerationConfig.from_dict(json.loads(self.generation_config_json))
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                raise ValueError(f"invalid accompaniment config: {exc}") from exc

    @classmethod
    def from_hiro_file(cls, path: str | Path) -> "VocalProductionSession":
        source = Path(path).expanduser()
        score = load_hiro_interchange(source)
        return cls.from_vocal_score(score, source_path=str(source))

    @classmethod
    def from_vocal_score(
        cls,
        score: Score,
        *,
        source_path: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> "VocalProductionSession":
        _require_vocal_only_score(score)
        source_metadata = dict(metadata or {})
        if source_path:
            source_metadata["source_file_name"] = Path(source_path).name
        source_metadata["source_application"] = "hiro-ust"
        source_metadata["source_format"] = HIRO_INTERCHANGE_FORMAT
        snapshot = _canonical_json(score.to_dict())
        return cls(
            vocal_score_json=snapshot,
            vocal_fingerprint=_fingerprint_vocal_score(score),
            metadata_json=_canonical_json(source_metadata),
        )

    @property
    def vocal_score(self) -> Score:
        """Return a detached copy of the locked HIRO source snapshot."""
        score = Score.from_dict(json.loads(self.vocal_score_json))
        if _fingerprint_vocal_score(score) != self.vocal_fingerprint:
            raise ValueError("HIRO vocal source has changed; refusing to continue")
        return score

    @property
    def accompaniment_score(self) -> Score | None:
        if self.accompaniment_score_json is None:
            return None
        score = Score.from_dict(json.loads(self.accompaniment_score_json))
        if any(is_vocal_event(event) for event in score.events):
            raise ValueError("stored accompaniment unexpectedly contains vocal events")
        return score

    @property
    def generation_config(self) -> GenerationConfig | None:
        if self.generation_config_json is None:
            return None
        return GenerationConfig.from_dict(json.loads(self.generation_config_json))

    @property
    def metadata(self) -> dict[str, Any]:
        return json.loads(self.metadata_json)

    @property
    def has_accompaniment(self) -> bool:
        return self.accompaniment_score_json is not None

    def verify_vocal_lock(self) -> bool:
        """Recompute the source digest and raise if the locked source was altered."""
        return _fingerprint_vocal_score(self.vocal_score) == self.vocal_fingerprint

    def with_accompaniment(
        self,
        *,
        config: GenerationConfig | None = None,
        seed: int | str | None = None,
        structure: str | None = None,
        variation: int = 1,
        regenerate: str | None = None,
        counterline_policy: str = "answer_gaps",
        follow_vocal_key: bool = True,
    ) -> "VocalProductionSession":
        """Generate a detached accompaniment candidate around locked HIRO vocals."""
        if counterline_policy not in _COUNTERLINE_POLICIES:
            raise ValueError("counterline_policy must be answer_gaps, support, or off")
        source = self.vocal_score
        if len(source.meter_map.points) != 1:
            raise ValueError(
                "current vocal production requires one stable HIRO time signature; "
                "the original score remains unchanged"
            )
        meter = source.meter_map.points[0]
        source_bpm = float(source.tempo_map.bpm_at(0))
        if not 60.0 <= source_bpm <= 220.0:
            raise ValueError(
                "Reawarp accompaniment currently supports an initial tempo "
                "between 60 and 220 BPM; the HIRO score is unchanged"
            )
        end_beats = _score_end_beats(source)
        nominal_duration = float(end_beats) * 60.0 / source_bpm
        if nominal_duration > 180.0:
            raise ValueError("HIRO score exceeds Reawarp's 180-second generation limit")
        generation_duration = max(5.0, nominal_duration)
        profile = _vocal_profile(source)
        root, scale, _key_source = _key_context(source)
        register = int(np.clip(round(profile["median_pitch"] - 12.0 - 48.0), -24, 24))
        base = config or self.generation_config or GenerationConfig()
        overrides: dict[str, Any] = {
            "bpm": source_bpm,
            "duration": generation_duration,
            "meter_numerator": int(meter.numerator),
            "meter_denominator": int(meter.denominator),
            "include_melody": counterline_policy != "off",
        }
        if seed is not None:
            overrides["seed"] = seed
        if structure is not None:
            overrides["structure"] = structure
        if follow_vocal_key:
            overrides.update(
                {
                    "melody_root": root,
                    "melody_scale": scale,
                    "melody_register_semitones": register,
                }
            )
        generation_config = replace(base, **overrides)
        plan = build_score_generation_plan(
            generation_config, regenerate=regenerate, variation=variation
        )
        accompaniment = _adapt_accompaniment(
            plan.score,
            source,
            counterline_policy=counterline_policy,
            root=root,
            config=generation_config,
        )
        metadata = self.metadata
        metadata.update(
            {
                "last_generation": {
                    "seed": generation_config.seed,
                    "structure": generation_config.structure,
                    "variation": variation,
                    "regenerate": regenerate,
                    "counterline_policy": counterline_policy,
                    "source_vocal_fingerprint": self.vocal_fingerprint,
                },
                "vocal_profile": profile,
            }
        )
        return replace(
            self,
            accompaniment_score_json=_canonical_json(accompaniment.to_dict()),
            generation_config_json=_canonical_json(generation_config.to_dict()),
            counterline_policy=counterline_policy,
            metadata_json=_canonical_json(metadata),
        )

    def combined_score(self) -> Score:
        """Merge vocal and accompaniment events while retaining source vocal records."""
        source = self.vocal_score
        accompaniment = self.accompaniment_score
        if accompaniment is None:
            raise ValueError("generate accompaniment before creating a combined score")
        vocal_count = len(vocal_events(source))
        vocal_ids = set(vocal_voice_ids(source))
        generated_roles = {
            event.voice_id
            for event in accompaniment.events
            if event.voice_id in vocal_ids
        }
        if any(event.voice_id == "break" for event in accompaniment.events):
            generated_roles.add("sample_break")
        namespace = "reawarp_"
        while any(f"{namespace}{role}" in vocal_ids for role in generated_roles):
            namespace = (
                "reawarp_instrument_"
                if namespace == "reawarp_"
                else f"reawarp_instrument_{namespace}"
            )
        merged_events = list(source.events)
        for event in accompaniment.events:
            parameters = dict(event.parameters)
            parameters["reawarp_source_event_id"] = event.event_id
            merged_events.append(
                replace(
                    event,
                    event_id=f"reawarp-accompaniment-{event.event_id}",
                    voice_id=(
                        f"{namespace}{event.voice_id}"
                        if event.voice_id in vocal_ids else event.voice_id
                    ),
                    parameters={**parameters, "reawarp_voice_role": event.voice_id},
                )
            )
        metadata = dict(accompaniment.metadata)
        metadata.update(source.metadata)
        metadata["render_stems"] = list(
            dict.fromkeys([*accompaniment.metadata.get("render_stems", []), "bass"])
        )
        metadata["vocal_production"] = {
            "format": SESSION_FORMAT,
            "schema_version": SESSION_SCHEMA_VERSION,
            "source_application": "hiro-ust",
            "source_fingerprint": self.vocal_fingerprint,
            "vocal_event_count": vocal_count,
            "counterline_policy": self.counterline_policy,
            "phoneme_alignment_policy": (
                "immutable unless accept_vocal_revision(confirm_vocal_edit=True)"
            ),
            "accompaniment_event_count": len(accompaniment.events),
            "instrument_voice_namespace": namespace,
        }
        return replace(
            source,
            title=f"{source.title} — Reawarp vocal production",
            events=tuple(merged_events),
            harmonic_context=accompaniment.harmonic_context,
            sonorities=accompaniment.sonorities,
            sonority_plan=accompaniment.sonority_plan,
            bass_plan=accompaniment.bass_plan,
            orchestration_plan=accompaniment.orchestration_plan,
            metadata=metadata,
        )

    def accept_vocal_revision(
        self,
        revised_score: Score,
        *,
        confirm_vocal_edit: bool = False,
        reason: str = "explicit HIRO vocal revision",
    ) -> "VocalProductionSession":
        """Accept a deliberate vocal re-import and invalidate its old accompaniment."""
        if confirm_vocal_edit is not True:
            raise ValueError(
                "confirm_vocal_edit=True is required to replace the locked HIRO source"
            )
        _require_vocal_only_score(revised_score)
        revised = VocalProductionSession.from_vocal_score(revised_score)
        if revised.vocal_fingerprint == self.vocal_fingerprint:
            raise ValueError(
                "re-imported HIRO score is identical; no vocal revision was detected"
            )
        metadata = self.metadata
        metadata["accepted_vocal_revision"] = {
            "parent_fingerprint": self.vocal_fingerprint,
            "new_fingerprint": revised.vocal_fingerprint,
            "reason": str(reason),
            "accompaniment_invalidated": self.has_accompaniment,
        }
        return replace(revised, metadata_json=_canonical_json(metadata))

    def to_dict(self) -> dict[str, Any]:
        self.verify_vocal_lock()
        return {
            "format": SESSION_FORMAT,
            "schema_version": SESSION_SCHEMA_VERSION,
            "vocal_fingerprint": self.vocal_fingerprint,
            "vocal_score": json.loads(self.vocal_score_json),
            "accompaniment_score": (
                None if self.accompaniment_score_json is None
                else json.loads(self.accompaniment_score_json)
            ),
            "generation_config": (
                None if self.generation_config_json is None
                else json.loads(self.generation_config_json)
            ),
            "counterline_policy": self.counterline_policy,
            "metadata": self.metadata,
        }

    def save(self, path: str | Path) -> Path:
        destination = Path(path).expanduser()
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".tmp")
        temporary.write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(destination)
        return destination

    @classmethod
    def from_dict(cls, document: dict[str, Any]) -> "VocalProductionSession":
        if not isinstance(document, dict):
            raise ValueError("vocal production session must be a JSON object")
        if document.get("format") != SESSION_FORMAT:
            raise ValueError("unsupported vocal production session format")
        if document.get("schema_version") != SESSION_SCHEMA_VERSION:
            raise ValueError("unsupported vocal production session schema")
        score_data = document.get("vocal_score")
        if not isinstance(score_data, dict):
            raise ValueError("session is missing its vocal source score")
        vocal_score = Score.from_dict(score_data)
        fingerprint = str(document.get("vocal_fingerprint", ""))
        if _fingerprint_vocal_score(vocal_score) != fingerprint:
            raise ValueError("session vocal fingerprint does not match source score")
        accompaniment_data = document.get("accompaniment_score")
        config_data = document.get("generation_config")
        metadata = document.get("metadata", {})
        if not isinstance(metadata, dict):
            raise ValueError("session metadata must be an object")
        return cls(
            vocal_score_json=_canonical_json(vocal_score.to_dict()),
            vocal_fingerprint=fingerprint,
            accompaniment_score_json=(
                None if accompaniment_data is None else _canonical_json(accompaniment_data)
            ),
            generation_config_json=(
                None if config_data is None else _canonical_json(config_data)
            ),
            counterline_policy=str(document.get("counterline_policy", "answer_gaps")),
            metadata_json=_canonical_json(metadata),
        )

    @classmethod
    def load(cls, path: str | Path) -> "VocalProductionSession":
        source = Path(path).expanduser()
        try:
            document = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"could not load vocal production session: {exc}") from exc
        return cls.from_dict(document)

    def render_project(
        self,
        output_directory: str | Path,
        *,
        vocal_audio_path: str | Path | None = None,
        include_midi: bool = True,
        include_stems: bool = True,
        include_master: bool = True,
        engine: ReawarpEngine | None = None,
    ) -> ReawarpProject:
        """Render accompaniment on the HIRO tempo map and export a Reawarp project.

        An OpenUtau/UTAU WAV is an external audio asset. It is never time-stretched,
        resampled, or used to rewrite the symbolic vocal events.
        """
        source = self.vocal_score
        accompaniment = self.accompaniment_score
        config = self.generation_config
        if accompaniment is None or config is None:
            raise ValueError("generate accompaniment before rendering the session")
        combined = self.combined_score()
        end_beats = _score_end_beats(source)
        source_seconds = source.tempo_map.beat_to_seconds(end_beats)
        sample_rate = int(config.sample_rate)
        frame_count = max(int(round(max(5.0, source_seconds) * sample_rate)), 1)
        vocal_audio: np.ndarray | None = None
        vocal_audio_record: dict[str, Any] | None = None
        if vocal_audio_path is not None:
            audio_path = Path(vocal_audio_path).expanduser()
            try:
                vocal_audio, audio_rate = read_wav(audio_path)
            except (OSError, ValueError) as exc:
                raise ValueError(f"could not read rendered HIRO vocal WAV: {exc}") from exc
            if audio_rate != sample_rate:
                raise ValueError(
                    f"vocal WAV is {audio_rate} Hz but this session is {sample_rate} Hz; "
                    "export the vocal at the session sample rate (no implicit resampling)"
                )
            if vocal_audio.shape[1] == 1:
                vocal_audio = np.repeat(vocal_audio, 2, axis=1)
            audio_end = int(vocal_audio.shape[0])
            frame_count = max(frame_count, audio_end)
            vocal_audio_record = {
                "source_file_name": audio_path.name,
                "sample_rate": audio_rate,
                "frame_count": audio_end,
                "duration_seconds": audio_end / float(audio_rate),
                "alignment": "sample zero; no time-stretch or score shift",
            }
        output_duration = frame_count / float(sample_rate)
        if output_duration > 180.0:
            raise ValueError("rendered vocal production exceeds 180 seconds")

        last_generation = self.metadata.get("last_generation", {})
        plan = build_score_generation_plan(
            config,
            regenerate=last_generation.get("regenerate"),
            variation=int(last_generation.get("variation", 1)),
        )
        render_engine = engine or ReawarpEngine()
        rendered = render_engine.render_score(
            combined,
            sample_rate=sample_rate,
            frame_count=frame_count,
            config=config,
        )
        stems: dict[str, np.ndarray] = {}
        aliases = {"hat": "hats", "break": "synthetic_break"}
        namespace = str(
            combined.metadata.get("vocal_production", {}).get(
                "instrument_voice_namespace", "reawarp_"
            )
        )
        for voice_id, audio in rendered.stems.items():
            role = (
                voice_id[len(namespace):]
                if namespace and voice_id.startswith(namespace) else voice_id
            )
            stems[aliases.get(role, role)] = np.asarray(
                audio, dtype=np.float32
            ).copy()
        required = {"kick", "snare", "hats", "synthetic_break", "bass"}
        if config.include_melody:
            required.add("melody")
        for name in required:
            stems.setdefault(name, np.zeros((frame_count, 2), dtype=np.float32))

        if config.include_texture:
            texture = render_noise_texture(
                frame_count, sample_rate, plan.streams.get("texture_synthesis"),
                amount=0.055 + config.complexity * 0.045,
            )
            delayed = np.zeros_like(texture)
            delay = min(97, max(0, frame_count - 1))
            if delay:
                delayed[delay:] = texture[:-delay]
            envelope = _section_envelope(source, "texture", frame_count, sample_rate)
            stems["noise_texture"] = np.column_stack((texture, delayed)) * (
                envelope[:, None] * 0.72
            )
        if config.include_ambience:
            root = _key_context(source)[0]
            root_frequency = 440.0 * (2.0 ** ((36 + root - 69) / 12.0))
            ambience = render_ambience(
                frame_count, sample_rate, plan.streams.get("ambience_synthesis"),
                root_frequency=root_frequency, amount=config.ambience_level,
            )
            ambience *= _section_envelope(
                source, "ambience", frame_count, sample_rate
            )[:, None]
            stems["ambience"] = ambience
        if vocal_audio is not None:
            aligned = np.zeros((frame_count, 2), dtype=np.float32)
            aligned[: vocal_audio.shape[0]] = vocal_audio
            stems["vocal_audio"] = aligned

        peak_ceiling = 10.0 ** (-1.0 / 20.0)
        for name, audio in stems.items():
            if name == "vocal_audio":
                continue
            peak = float(np.max(np.abs(audio))) if audio.size else 0.0
            if peak > peak_ceiling:
                audio *= np.float32(peak_ceiling / peak)

        final_score = rendered.score or combined
        score_metadata = dict(final_score.metadata)
        score_metadata.update(
            {
                "duration_seconds": output_duration,
                "frame_count": frame_count,
                "sample_rate": sample_rate,
                "render_stems": list(stems),
                "vocal_production": {
                    **dict(score_metadata.get("vocal_production", {})),
                    "source_fingerprint": self.vocal_fingerprint,
                    "vocal_audio": vocal_audio_record,
                },
            }
        )
        final_score = replace(final_score, metadata=score_metadata)
        project_config = replace(config, duration=max(5.0, output_duration))
        project_metadata = dict(score_metadata)
        project_metadata.update(
            {
                "algorithm_version": ReawarpEngine.VERSION,
                "renderer_version": "reawarp-score-renderer",
                "vocal_production_session_schema": SESSION_SCHEMA_VERSION,
                "vocal_source_fingerprint": self.vocal_fingerprint,
                "vocal_audio": vocal_audio_record,
                "render_provenance": {
                    "source_timebase": "HIRO rational quarter-note beats and tempo map",
                    "vocal_alignment": (
                        "symbolic source locked; audio sample zero aligned to score zero"
                    ),
                    "vocal_audio_resampling": False,
                    "vocal_audio_time_stretch": False,
                    "sample_rate": sample_rate,
                    "frame_count": frame_count,
                },
            }
        )
        project = ReawarpProject(
            config=project_config,
            sample_rate=sample_rate,
            stems=stems,
            events=score_to_legacy_project_events(final_score),
            metadata=project_metadata,
            score=final_score,
        )
        project.export(
            output_directory,
            include_midi=include_midi,
            include_stems=include_stems,
            include_master=include_master,
        )
        return project


__all__ = [
    "SESSION_FORMAT",
    "SESSION_SCHEMA_VERSION",
    "VocalProductionSession",
]
