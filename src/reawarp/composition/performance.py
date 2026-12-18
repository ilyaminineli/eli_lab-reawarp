"""Versioned domain records for bounded Autonomous Performance sessions.

This module owns session intent, state and provenance. Musical policy stays in
an injected provider; this layer does not generate or rank musical material.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field, replace
from fractions import Fraction
from typing import Any, Mapping

from reawarp.composition.brief import BRIEF_ROLES
from reawarp.composition.section_memory import SectionMemory
from reawarp.config import GenerationConfig

PERFORMANCE_FORMAT = "eli_lab_reawarp_performance"
PERFORMANCE_BRIEF_FORMAT = "eli_lab_reawarp_performance_brief"
PERFORMANCE_STATE_FORMAT = "eli_lab_reawarp_performance_state"
PERFORMANCE_DECISION_FORMAT = "eli_lab_reawarp_performance_decision"
PERFORMANCE_SCHEMA_VERSION = 1
PERFORMANCE_PROFILES = frozenset(
    {
        "CHAOTIC",
        "ORGANIC",
        "FRACTURED",
        "HYPERACTIVE",
        "HYPNOTIC",
        "ASYMMETRIC",
        "AMBIENT",
        "HYBRID",
    }
)
PERFORMANCE_STATES = frozenset(
    {
        "idle",
        "validating",
        "generating",
        "checkpointed",
        "finalizing",
        "completed",
        "cancelled",
        "failed",
    }
)
PERFORMANCE_TARGET_KINDS = frozenset(
    {"performance", "section", "phrase", "role", "motif", "sound_object"}
)
PERFORMANCE_DECISION_OUTCOMES = frozenset(
    {"proposed", "accepted", "rejected", "applied"}
)
MAX_PERFORMANCE_SECONDS = 180.0
MAX_PERFORMANCE_SECTIONS = 128
MAX_PERFORMANCE_DECISIONS = 4096


def _text(value: Any, name: str) -> str:
    result = str(value).strip()
    if not result:
        raise ValueError(f"{name} cannot be empty")
    return result


def _unique_texts(values: Any, name: str) -> tuple[str, ...]:
    result = tuple(_text(item, name) for item in values)
    if len(result) != len(set(result)):
        raise ValueError(f"{name} values must be unique")
    return result


def _json_object(value: Mapping[str, Any], name: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{name} must be a JSON object")
    try:
        return json.loads(
            json.dumps(
                dict(value),
                sort_keys=True,
                ensure_ascii=False,
                allow_nan=False,
            )
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"{name} must contain finite JSON-compatible values"
        ) from exc


def _unit(value: Any, name: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be between zero and one")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be between zero and one") from exc
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise ValueError(f"{name} must be between zero and one")
    return result


def _positive_int(value: Any, name: str, *, allow_zero: bool = False) -> int:
    minimum = 0 if allow_zero else 1
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        qualifier = "non-negative" if allow_zero else "positive"
        raise ValueError(f"{name} must be a {qualifier} integer")
    return value


def _beat(value: Any, name: str) -> Fraction:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a non-negative rational beat")
    try:
        result = value if isinstance(value, Fraction) else Fraction(str(value))
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError(
            f"{name} must be a non-negative rational beat") from exc
    if result < 0:
        raise ValueError(f"{name} must be a non-negative rational beat")
    return result


def _sha256(value: Any, name: str, *, optional: bool = False) -> str | None:
    if optional and value is None:
        return None
    if not isinstance(value, str) or len(value) != 64:
        raise ValueError(f"{name} must be a SHA-256 digest")
    normalized = value.casefold()
    if any(character not in "0123456789abcdef" for character in normalized):
        raise ValueError(f"{name} must be a SHA-256 digest")
    return normalized


def _seed(value: Any) -> int | str:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError("performance seed must be an integer or string")
    if isinstance(value, str) and not value.strip():
        raise ValueError("performance seed cannot be empty")
    if isinstance(value, int) and value < 0:
        raise ValueError("performance seed must be non-negative")
    return value


def _schema_version(value: Any, model_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{model_name} schema_version must be an integer")
    if value != PERFORMANCE_SCHEMA_VERSION:
        raise ValueError(
            f"unsupported {model_name} schema version: {value}"
        )
    return value


@dataclass(frozen=True, slots=True)
class PerformanceBrief:
    """User-authored bounds and intent for one offline performance session."""

    performance_id: str
    title: str
    profile: str
    seed: int | str
    base_config: Mapping[str, Any] = field(
        default_factory=lambda: GenerationConfig().to_dict()
    )
    duration_seconds: float = 24.0
    tempo_bounds: tuple[float, float] = (60.0, 220.0)
    chaos: float = 0.5
    density: float = 0.5
    mutation: float = 0.5
    space: float = 0.5
    description: str = ""
    source_mode: str = "from_scratch"
    source_project_fingerprint: str | None = None
    source_project_revision: str | None = None
    source_asset_hashes: tuple[str, ...] = ()
    source_material_ids: tuple[str, ...] = ()
    output_roles: tuple[str, ...] = (
        "kick",
        "snare",
        "hat",
        "break",
        "melody",
        "texture",
        "ambience",
    )
    locked_roles: tuple[str, ...] = ()
    pinned_motif_ids: tuple[str, ...] = ()
    frozen_phrase_ids: tuple[str, ...] = ()
    protected_source_assets: tuple[str, ...] = ()
    max_sections: int = 32
    max_decisions: int = 256
    max_wall_seconds: float = 600.0
    seed_policy_version: int = 1
    schema_version: int = PERFORMANCE_SCHEMA_VERSION

    def __post_init__(self) -> None:
        _schema_version(self.schema_version, "performance brief")
        object.__setattr__(
            self, "performance_id", _text(
                self.performance_id, "performance_id")
        )
        object.__setattr__(self, "title", _text(
            self.title, "performance title"))
        profile = str(self.profile).strip().upper()
        if profile not in PERFORMANCE_PROFILES:
            raise ValueError(
                f"unsupported performance profile: {self.profile!r}")
        object.__setattr__(self, "profile", profile)
        object.__setattr__(self, "seed", _seed(self.seed))

        try:
            duration = float(self.duration_seconds)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("performance duration must be finite") from exc
        if (
            not math.isfinite(duration)
            or not 5.0 <= duration <= MAX_PERFORMANCE_SECONDS
        ):
            raise ValueError(
                "performance duration must be between 5 and 180 seconds"
            )
        object.__setattr__(self, "duration_seconds", duration)

        try:
            bounds = tuple(float(value) for value in self.tempo_bounds)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(
                "tempo_bounds must contain two finite BPM values") from exc
        if (
            len(bounds) != 2
            or not all(math.isfinite(value) for value in bounds)
            or bounds[0] < 60.0
            or bounds[1] > 220.0
            or bounds[0] > bounds[1]
        ):
            raise ValueError("tempo_bounds must be ordered within 60–220 BPM")
        object.__setattr__(self, "tempo_bounds", bounds)

        config_record = _json_object(
            self.base_config, "performance base_config")
        try:
            config = GenerationConfig.from_dict(config_record)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"invalid performance base_config: {exc}") from exc
        if not bounds[0] <= float(config.bpm) <= bounds[1]:
            raise ValueError(
                "base GenerationConfig BPM must fall within tempo_bounds"
            )
        object.__setattr__(self, "base_config", config.to_dict())

        for name in ("chaos", "density", "mutation", "space"):
            object.__setattr__(self, name, _unit(getattr(self, name), name))

        if self.source_mode not in {"from_scratch", "from_material"}:
            raise ValueError(
                "source_mode must be from_scratch or from_material")
        source_fingerprint = _sha256(
            self.source_project_fingerprint,
            "source project fingerprint",
            optional=True,
        )
        if self.source_mode == "from_material" and source_fingerprint is None:
            raise ValueError(
                "from_material requires a source project fingerprint"
            )
        if self.source_mode == "from_scratch" and source_fingerprint is not None:
            raise ValueError(
                "from_scratch cannot declare a source project fingerprint"
            )
        object.__setattr__(
            self, "source_project_fingerprint", source_fingerprint
        )
        if self.source_project_revision is not None:
            object.__setattr__(
                self,
                "source_project_revision",
                _text(self.source_project_revision, "source_project_revision"),
            )

        hashes = tuple(
            _sha256(item, "source asset hash")
            for item in self.source_asset_hashes
        )
        if len(hashes) != len(set(hashes)):
            raise ValueError("source asset hashes must be unique")
        object.__setattr__(self, "source_asset_hashes", hashes)
        object.__setattr__(
            self,
            "source_material_ids",
            _unique_texts(self.source_material_ids, "source material ID"),
        )
        output_roles = _unique_texts(self.output_roles, "output role")
        locked_roles = _unique_texts(self.locked_roles, "locked role")
        invalid_roles = (set(output_roles) | set(locked_roles)) - BRIEF_ROLES
        if invalid_roles:
            raise ValueError(
                "unknown performance role(s): " +
                ", ".join(sorted(invalid_roles))
            )
        object.__setattr__(self, "output_roles", output_roles)
        object.__setattr__(self, "locked_roles", locked_roles)
        object.__setattr__(
            self,
            "pinned_motif_ids",
            _unique_texts(self.pinned_motif_ids, "pinned motif ID"),
        )
        object.__setattr__(
            self,
            "frozen_phrase_ids",
            _unique_texts(self.frozen_phrase_ids, "frozen phrase ID"),
        )
        object.__setattr__(
            self,
            "protected_source_assets",
            _unique_texts(self.protected_source_assets,
                          "protected source asset"),
        )

        sections = _positive_int(self.max_sections, "max_sections")
        decisions = _positive_int(self.max_decisions, "max_decisions")
        if sections > MAX_PERFORMANCE_SECTIONS:
            raise ValueError(
                f"max_sections cannot exceed {MAX_PERFORMANCE_SECTIONS}"
            )
        if decisions > MAX_PERFORMANCE_DECISIONS:
            raise ValueError(
                f"max_decisions cannot exceed {MAX_PERFORMANCE_DECISIONS}"
            )
        object.__setattr__(self, "max_sections", sections)
        object.__setattr__(self, "max_decisions", decisions)
        try:
            wall_seconds = float(self.max_wall_seconds)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(
                "max_wall_seconds must be finite and positive") from exc
        if not math.isfinite(wall_seconds) or wall_seconds <= 0:
            raise ValueError("max_wall_seconds must be finite and positive")
        object.__setattr__(self, "max_wall_seconds", wall_seconds)
        object.__setattr__(
            self,
            "seed_policy_version",
            _positive_int(self.seed_policy_version, "seed_policy_version"),
        )
        object.__setattr__(self, "description", str(self.description).strip())

    @property
    def generation_config(self) -> GenerationConfig:
        """Return validated settings compiled to this session's tempo/duration/seed."""
        base = GenerationConfig.from_dict(dict(self.base_config))
        return replace(
            base,
            duration=self.duration_seconds,
            seed=self.seed,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": PERFORMANCE_BRIEF_FORMAT,
            "schema_version": self.schema_version,
            "performance_id": self.performance_id,
            "title": self.title,
            "profile": self.profile,
            "seed": self.seed,
            "base_config": dict(self.base_config),
            "duration_seconds": self.duration_seconds,
            "tempo_bounds": list(self.tempo_bounds),
            "chaos": self.chaos,
            "density": self.density,
            "mutation": self.mutation,
            "space": self.space,
            "description": self.description,
            "source_mode": self.source_mode,
            "source_project_fingerprint": self.source_project_fingerprint,
            "source_project_revision": self.source_project_revision,
            "source_asset_hashes": list(self.source_asset_hashes),
            "source_material_ids": list(self.source_material_ids),
            "output_roles": list(self.output_roles),
            "locked_roles": list(self.locked_roles),
            "pinned_motif_ids": list(self.pinned_motif_ids),
            "frozen_phrase_ids": list(self.frozen_phrase_ids),
            "protected_source_assets": list(self.protected_source_assets),
            "max_sections": self.max_sections,
            "max_decisions": self.max_decisions,
            "max_wall_seconds": self.max_wall_seconds,
            "seed_policy_version": self.seed_policy_version,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PerformanceBrief":
        if data.get("format") not in {None, PERFORMANCE_BRIEF_FORMAT}:
            raise ValueError("not a Reawarp performance brief")
        version = data.get("schema_version", PERFORMANCE_SCHEMA_VERSION)
        _schema_version(version, "performance brief")
        record = dict(data)
        for name in (
            "tempo_bounds",
            "source_asset_hashes",
            "source_material_ids",
            "output_roles",
            "locked_roles",
            "pinned_motif_ids",
            "frozen_phrase_ids",
            "protected_source_assets",
        ):
            if name in record and name != "tempo_bounds":
                record[name] = tuple(record[name])
        if "tempo_bounds" in record:
            record["tempo_bounds"] = tuple(record["tempo_bounds"])
        record.pop("format", None)
        return cls(**record)


@dataclass(frozen=True, slots=True)
class PerformanceState:
    """Checkpointable state; SectionMemory remains the canonical musical memory."""

    performance_id: str
    revision: int = 0
    status: str = "idle"
    current_section_id: str | None = None
    current_phrase_id: str | None = None
    position_beats: Fraction = Fraction(0)
    macro_state: Mapping[str, Any] = field(default_factory=dict)
    active_motif_ids: tuple[str, ...] = ()
    active_sound_object_ids: tuple[str, ...] = ()
    locked_roles: tuple[str, ...] = ()
    pinned_motif_ids: tuple[str, ...] = ()
    frozen_phrase_ids: tuple[str, ...] = ()
    section_memory: Mapping[str, Any] | None = None
    recent_operations: tuple[Mapping[str, Any], ...] = ()
    decision_index: int = 0
    decision_ids: tuple[str, ...] = ()
    seed_counters: Mapping[str, Any] = field(default_factory=dict)
    source_project_fingerprint: str | None = None
    project_fingerprint: str | None = None
    budget_consumption: Mapping[str, Any] = field(default_factory=dict)
    stop_reason: str = ""
    schema_version: int = PERFORMANCE_SCHEMA_VERSION

    def __post_init__(self) -> None:
        _schema_version(self.schema_version, "performance state")
        object.__setattr__(
            self, "performance_id", _text(
                self.performance_id, "performance_id")
        )
        if self.status not in PERFORMANCE_STATES:
            raise ValueError(f"unsupported performance state: {self.status}")
        object.__setattr__(
            self, "revision", _positive_int(
                self.revision, "revision", allow_zero=True)
        )
        object.__setattr__(
            self,
            "position_beats",
            _beat(self.position_beats, "performance position"),
        )
        for name in ("current_section_id", "current_phrase_id"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, _text(value, name))

        macros = _json_object(self.macro_state, "performance macro_state")
        allowed_macros = {
            "energy",
            "density",
            "tension",
            "brightness",
            "spatial_intent",
            "rhythmic_instability",
        }
        unknown_macros = set(macros) - allowed_macros
        if unknown_macros:
            raise ValueError(
                "unknown performance macro state: "
                + ", ".join(sorted(unknown_macros))
            )
        for name, value in tuple(macros.items()):
            macros[name] = _unit(value, name)
        object.__setattr__(self, "macro_state", macros)

        for name in (
            "active_motif_ids",
            "active_sound_object_ids",
            "locked_roles",
            "pinned_motif_ids",
            "frozen_phrase_ids",
            "decision_ids",
        ):
            values = _unique_texts(getattr(self, name), name)
            if name == "locked_roles" and set(values) - BRIEF_ROLES:
                raise ValueError(
                    "performance state contains an unknown locked role")
            object.__setattr__(self, name, values)

        memory = self.section_memory
        if memory is not None:
            try:
                normalized_memory = (
                    memory
                    if isinstance(memory, SectionMemory)
                    else SectionMemory.from_dict(memory)
                )
            except (TypeError, ValueError, KeyError) as exc:
                raise ValueError(f"invalid section memory: {exc}") from exc
            object.__setattr__(self, "section_memory",
                               normalized_memory.to_dict())

        operations = tuple(
            _json_object(item, "recent operation") for item in self.recent_operations
        )
        object.__setattr__(self, "recent_operations", operations)

        object.__setattr__(
            self,
            "decision_index",
            _positive_int(self.decision_index,
                          "decision_index", allow_zero=True),
        )
        if len(self.decision_ids) > self.decision_index:
            raise ValueError("decision_ids cannot exceed decision_index")
        counters = _json_object(self.seed_counters, "seed_counters")
        for name, value in counters.items():
            _text(name, "seed counter name")
            _positive_int(value, f"seed counter {name}", allow_zero=True)
        object.__setattr__(self, "seed_counters", counters)

        for field_name in (
            "source_project_fingerprint",
            "project_fingerprint",
        ):
            value = _sha256(
                getattr(self, field_name),
                field_name.replace("_", " "),
                optional=True,
            )
            object.__setattr__(self, field_name, value)

        budget = _json_object(self.budget_consumption, "budget_consumption")
        object.__setattr__(self, "budget_consumption", budget)
        object.__setattr__(self, "stop_reason", str(self.stop_reason).strip())

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": PERFORMANCE_STATE_FORMAT,
            "schema_version": self.schema_version,
            "performance_id": self.performance_id,
            "revision": self.revision,
            "status": self.status,
            "current_section_id": self.current_section_id,
            "current_phrase_id": self.current_phrase_id,
            "position_beats": str(self.position_beats),
            "macro_state": dict(self.macro_state),
            "active_motif_ids": list(self.active_motif_ids),
            "active_sound_object_ids": list(self.active_sound_object_ids),
            "locked_roles": list(self.locked_roles),
            "pinned_motif_ids": list(self.pinned_motif_ids),
            "frozen_phrase_ids": list(self.frozen_phrase_ids),
            "section_memory": (
                None if self.section_memory is None else dict(
                    self.section_memory)
            ),
            "recent_operations": [dict(item) for item in self.recent_operations],
            "decision_index": self.decision_index,
            "decision_ids": list(self.decision_ids),
            "seed_counters": dict(self.seed_counters),
            "source_project_fingerprint": self.source_project_fingerprint,
            "project_fingerprint": self.project_fingerprint,
            "budget_consumption": dict(self.budget_consumption),
            "stop_reason": self.stop_reason,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PerformanceState":
        if data.get("format") not in {None, PERFORMANCE_STATE_FORMAT}:
            raise ValueError("not a Reawarp performance state")
        version = data.get("schema_version", PERFORMANCE_SCHEMA_VERSION)
        _schema_version(version, "performance state")
        record = dict(data)
        for name in (
            "active_motif_ids",
            "active_sound_object_ids",
            "locked_roles",
            "pinned_motif_ids",
            "frozen_phrase_ids",
            "recent_operations",
            "decision_ids",
        ):
            if name in record:
                record[name] = tuple(record[name])
        record.pop("format", None)
        return cls(**record)


@dataclass(frozen=True, slots=True)
class PerformanceDecision:
    """Inspectable autonomous command proposal and execution outcome."""

    performance_id: str
    action_id: str
    decision_index: int
    target_kind: str
    target_id: str | None
    operation: str
    operation_version: str
    reason: str
    source_revision: int
    source_fingerprint: str
    parameters: Mapping[str, Any]
    seed_stream: str
    seed: int
    mutable_fields: tuple[str, ...] = ()
    changed_dimensions: tuple[str, ...] = ()
    preserved_dimensions: tuple[str, ...] = ()
    candidate_ids: tuple[str, ...] = ()
    selected_candidate_id: str | None = None
    outcome: str = "proposed"
    schema_version: int = PERFORMANCE_SCHEMA_VERSION

    def __post_init__(self) -> None:
        _schema_version(self.schema_version, "performance decision")
        for name in ("performance_id", "action_id", "operation", "operation_version", "reason", "seed_stream"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        object.__setattr__(
            self,
            "decision_index",
            _positive_int(self.decision_index, "decision_index"),
        )
        if self.target_kind not in PERFORMANCE_TARGET_KINDS:
            raise ValueError(
                f"unsupported performance decision target: {self.target_kind}")
        if self.target_kind == "performance":
            if self.target_id is not None:
                object.__setattr__(self, "target_id", _text(
                    self.target_id, "target_id"))
        else:
            object.__setattr__(self, "target_id", _text(
                self.target_id, "target_id"))
        object.__setattr__(
            self,
            "source_revision",
            _positive_int(self.source_revision,
                          "source_revision", allow_zero=True),
        )
        object.__setattr__(
            self, "source_fingerprint", _sha256(
                self.source_fingerprint, "source fingerprint")
        )
        object.__setattr__(
            self, "parameters", _json_object(
                self.parameters, "decision parameters")
        )
        object.__setattr__(self, "seed", _positive_int(
            self.seed, "decision seed", allow_zero=True))
        for name in ("mutable_fields", "changed_dimensions", "preserved_dimensions", "candidate_ids"):
            object.__setattr__(self, name, _unique_texts(
                getattr(self, name), name))
        conflict = set(self.changed_dimensions) & set(
            self.preserved_dimensions)
        if conflict:
            raise ValueError(
                "a decision dimension cannot be both changed and preserved: "
                + ", ".join(sorted(conflict))
            )
        if self.selected_candidate_id is not None:
            selected = _text(self.selected_candidate_id,
                             "selected_candidate_id")
            if selected not in self.candidate_ids:
                raise ValueError(
                    "selected_candidate_id must occur in candidate_ids")
            object.__setattr__(self, "selected_candidate_id", selected)
        if self.outcome not in PERFORMANCE_DECISION_OUTCOMES:
            raise ValueError(
                f"unsupported performance decision outcome: {self.outcome}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": PERFORMANCE_DECISION_FORMAT,
            "schema_version": self.schema_version,
            "performance_id": self.performance_id,
            "action_id": self.action_id,
            "decision_index": self.decision_index,
            "target_kind": self.target_kind,
            "target_id": self.target_id,
            "operation": self.operation,
            "operation_version": self.operation_version,
            "reason": self.reason,
            "source_revision": self.source_revision,
            "source_fingerprint": self.source_fingerprint,
            "parameters": dict(self.parameters),
            "seed_stream": self.seed_stream,
            "seed": self.seed,
            "mutable_fields": list(self.mutable_fields),
            "changed_dimensions": list(self.changed_dimensions),
            "preserved_dimensions": list(self.preserved_dimensions),
            "candidate_ids": list(self.candidate_ids),
            "selected_candidate_id": self.selected_candidate_id,
            "outcome": self.outcome,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PerformanceDecision":
        if data.get("format") not in {None, PERFORMANCE_DECISION_FORMAT}:
            raise ValueError("not a Reawarp performance decision")
        version = data.get("schema_version", PERFORMANCE_SCHEMA_VERSION)
        _schema_version(version, "performance decision")
        record = dict(data)
        for name in (
            "mutable_fields",
            "changed_dimensions",
            "preserved_dimensions",
            "candidate_ids",
        ):
            if name in record:
                record[name] = tuple(record[name])
        record.pop("format", None)
        return cls(**record)


@dataclass(frozen=True, slots=True)
class PerformanceRecord:
    """Durable session manifest stored with the generated Reawarp project."""

    performance_id: str
    brief: PerformanceBrief
    state: PerformanceState
    decisions: tuple[PerformanceDecision, ...] = ()
    source_project_fingerprint: str | None = None
    output_project_fingerprint: str | None = None
    source_asset_hashes: tuple[str, ...] = ()
    engine_versions: Mapping[str, Any] = field(default_factory=dict)
    render_hashes: Mapping[str, Any] = field(default_factory=dict)
    diagnostics: Mapping[str, Any] = field(default_factory=dict)
    stop_reason: str = ""
    human_review_notes: tuple[str, ...] = ()
    schema_version: int = PERFORMANCE_SCHEMA_VERSION

    def __post_init__(self) -> None:
        _schema_version(self.schema_version, "performance record")
        object.__setattr__(
            self, "performance_id", _text(
                self.performance_id, "performance_id")
        )
        brief = (
            self.brief
            if isinstance(self.brief, PerformanceBrief)
            else PerformanceBrief.from_dict(self.brief)
        )
        state = (
            self.state
            if isinstance(self.state, PerformanceState)
            else PerformanceState.from_dict(self.state)
        )
        if brief.performance_id != self.performance_id or state.performance_id != self.performance_id:
            raise ValueError(
                "performance record components belong to a different performance")
        object.__setattr__(self, "brief", brief)
        object.__setattr__(self, "state", state)

        decisions = tuple(
            item
            if isinstance(item, PerformanceDecision)
            else PerformanceDecision.from_dict(item)
            for item in self.decisions
        )
        if any(item.performance_id != self.performance_id for item in decisions):
            raise ValueError(
                "performance decisions belong to a different performance")
        indices = [item.decision_index for item in decisions]
        if indices != sorted(indices) or len(indices) != len(set(indices)):
            raise ValueError(
                "performance decisions must be ordered with unique indexes")
        if state.decision_index < (indices[-1] if indices else 0):
            raise ValueError(
                "performance state cannot precede its decision history")
        if state.decision_ids and not {
            item.action_id for item in decisions
        }.issubset(set(state.decision_ids)):
            raise ValueError(
                "performance state omits IDs from its decision history")
        object.__setattr__(self, "decisions", decisions)

        source_fingerprint = _sha256(
            self.source_project_fingerprint,
            "source project fingerprint",
            optional=True,
        )
        if brief.source_mode == "from_material":
            if source_fingerprint != brief.source_project_fingerprint:
                raise ValueError(
                    "performance record source project fingerprint does not match its brief"
                )
        elif source_fingerprint is not None:
            raise ValueError(
                "from_scratch performance cannot record a source project")
        output_fingerprint = _sha256(
            self.output_project_fingerprint,
            "output project fingerprint",
            optional=True,
        )
        object.__setattr__(
            self, "source_project_fingerprint", source_fingerprint)
        object.__setattr__(
            self, "output_project_fingerprint", output_fingerprint)

        hashes = tuple(_sha256(item, "source asset hash")
                       for item in self.source_asset_hashes)
        if len(hashes) != len(set(hashes)):
            raise ValueError("performance source asset hashes must be unique")
        object.__setattr__(self, "source_asset_hashes", hashes)

        versions = _json_object(self.engine_versions, "engine_versions")
        if any(not isinstance(value, (str, int, float)) for value in versions.values()):
            raise ValueError(
                "engine version values must be scalar identifiers")
        object.__setattr__(self, "engine_versions", versions)
        render_hashes = _json_object(self.render_hashes, "render_hashes")
        for name, value in render_hashes.items():
            _sha256(value, f"render hash {name}")
        object.__setattr__(self, "render_hashes", render_hashes)
        object.__setattr__(
            self, "diagnostics", _json_object(
                self.diagnostics, "performance diagnostics")
        )
        object.__setattr__(self, "stop_reason", str(self.stop_reason).strip())
        object.__setattr__(
            self,
            "human_review_notes",
            tuple(str(item).strip() for item in self.human_review_notes),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": PERFORMANCE_FORMAT,
            "schema_version": self.schema_version,
            "performance_id": self.performance_id,
            "brief": self.brief.to_dict(),
            "state": self.state.to_dict(),
            "decisions": [item.to_dict() for item in self.decisions],
            "source_project_fingerprint": self.source_project_fingerprint,
            "output_project_fingerprint": self.output_project_fingerprint,
            "source_asset_hashes": list(self.source_asset_hashes),
            "engine_versions": dict(self.engine_versions),
            "render_hashes": dict(self.render_hashes),
            "diagnostics": dict(self.diagnostics),
            "stop_reason": self.stop_reason,
            "human_review_notes": list(self.human_review_notes),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PerformanceRecord":
        if data.get("format") not in {None, PERFORMANCE_FORMAT}:
            raise ValueError("not a Reawarp performance record")
        version = data.get("schema_version", PERFORMANCE_SCHEMA_VERSION)
        _schema_version(version, "performance record")
        record = dict(data)
        record["brief"] = PerformanceBrief.from_dict(record["brief"])
        record["state"] = PerformanceState.from_dict(record["state"])
        record["decisions"] = tuple(
            PerformanceDecision.from_dict(item)
            for item in record.get("decisions", ())
        )
        for name in ("source_asset_hashes", "human_review_notes"):
            if name in record:
                record[name] = tuple(record[name])
        record.pop("format", None)
        return cls(**record)
