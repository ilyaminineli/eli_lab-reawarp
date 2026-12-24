"""Typed policy-provider boundary for autonomous performance profiles.

Research branches can implement providers behind this interface. The production
application never imports research modules implicitly or invents a fallback
policy when a profile has not been registered.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Mapping, Protocol

from reawarp.composition.performance import PERFORMANCE_PROFILES
from reawarp.composition.section_memory import SectionMemory
from reawarp.composition.brief import BRIEF_ROLES


class PerformancePolicyUnavailableError(RuntimeError):
    """Raised when a requested profile has no compatible policy provider."""


def _text(value: Any, name: str) -> str:
    result = str(value).strip()
    if not result:
        raise ValueError(f"{name} cannot be empty")
    return result


def _unique(values: Any, name: str) -> tuple[str, ...]:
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


def _sha256(value: Any, name: str) -> str:
    if not isinstance(value, str) or len(value) != 64:
        raise ValueError(f"{name} must be a SHA-256 digest")
    normalized = value.casefold()
    if any(ch not in "0123456789abcdef" for ch in normalized):
        raise ValueError(f"{name} must be a SHA-256 digest")
    return normalized


def _nonnegative_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer")
    return value


def _beat(value: Any) -> Fraction:
    if isinstance(value, bool):
        raise ValueError(
            "snapshot position must be a non-negative rational beat")
    try:
        result = value if isinstance(value, Fraction) else Fraction(str(value))
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError(
            "snapshot position must be a non-negative rational beat"
        ) from exc
    if result < 0:
        raise ValueError(
            "snapshot position must be a non-negative rational beat")
    return result


@dataclass(frozen=True, slots=True)
class PerformanceSnapshot:
    """Detached, serializable read-only context exposed to one policy decision."""

    performance_id: str
    revision: int
    project_fingerprint: str
    score_fingerprint: str
    position_beats: Fraction = Fraction(0)
    current_section_id: str | None = None
    current_phrase_id: str | None = None
    available_operations: tuple[str, ...] = ()
    section_ids: tuple[str, ...] = ()
    phrase_ids: tuple[str, ...] = ()
    active_motif_ids: tuple[str, ...] = ()
    active_sound_object_ids: tuple[str, ...] = ()
    active_roles: tuple[str, ...] = ()
    source_asset_hashes: tuple[str, ...] = ()
    section_memory: Mapping[str, Any] | None = None
    diagnostics: Mapping[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __post_init__(self) -> None:
        if self.schema_version != 1:
            raise ValueError(
                f"unsupported performance snapshot schema version: {self.schema_version}"
            )
        object.__setattr__(
            self, "performance_id", _text(
                self.performance_id, "performance_id")
        )
        object.__setattr__(self, "revision", _nonnegative_int(
            self.revision, "revision"))
        object.__setattr__(
            self, "project_fingerprint",
            _sha256(self.project_fingerprint, "project fingerprint"),
        )
        object.__setattr__(
            self, "score_fingerprint",
            _sha256(self.score_fingerprint, "Score fingerprint"),
        )
        object.__setattr__(self, "position_beats", _beat(self.position_beats))
        for name in ("current_section_id", "current_phrase_id"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, _text(value, name))
        for name in (
            "available_operations",
            "section_ids",
            "phrase_ids",
            "active_motif_ids",
            "active_sound_object_ids",
            "active_roles",
        ):
            values = _unique(getattr(self, name), name)
            object.__setattr__(self, name, values)
        unknown_roles = set(self.active_roles) - BRIEF_ROLES
        if unknown_roles:
            raise ValueError(
                "snapshot contains unknown roles: " +
                ", ".join(sorted(unknown_roles))
            )
        hashes = tuple(
            _sha256(item, "source asset hash") for item in self.source_asset_hashes
        )
        if len(hashes) != len(set(hashes)):
            raise ValueError("snapshot source asset hashes must be unique")
        object.__setattr__(self, "source_asset_hashes", hashes)
        if self.section_memory is not None:
            try:
                memory = (
                    self.section_memory
                    if isinstance(self.section_memory, SectionMemory)
                    else SectionMemory.from_dict(self.section_memory)
                )
            except (TypeError, ValueError, KeyError) as exc:
                raise ValueError(
                    f"invalid snapshot section memory: {exc}") from exc
            object.__setattr__(self, "section_memory", memory.to_dict())
        object.__setattr__(
            self, "diagnostics", _json_object(
                self.diagnostics, "snapshot diagnostics")
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "performance_id": self.performance_id,
            "revision": self.revision,
            "project_fingerprint": self.project_fingerprint,
            "score_fingerprint": self.score_fingerprint,
            "position_beats": str(self.position_beats),
            "current_section_id": self.current_section_id,
            "current_phrase_id": self.current_phrase_id,
            "available_operations": list(self.available_operations),
            "section_ids": list(self.section_ids),
            "phrase_ids": list(self.phrase_ids),
            "active_motif_ids": list(self.active_motif_ids),
            "active_sound_object_ids": list(self.active_sound_object_ids),
            "active_roles": list(self.active_roles),
            "source_asset_hashes": list(self.source_asset_hashes),
            "section_memory": (
                None if self.section_memory is None else dict(
                    self.section_memory)
            ),
            "diagnostics": dict(self.diagnostics),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PerformanceSnapshot":
        version = data.get("schema_version", 1)
        if version != 1:
            raise ValueError(
                f"unsupported performance snapshot schema version: {version}")
        record = dict(data)
        for name in (
            "available_operations",
            "section_ids",
            "phrase_ids",
            "active_motif_ids",
            "active_sound_object_ids",
            "active_roles",
            "source_asset_hashes",
        ):
            if name in record:
                record[name] = tuple(record[name])
        return cls(**record)


@dataclass(frozen=True, slots=True)
class PerformanceActionProposal:
    """Untrusted typed proposal returned by a musical policy provider."""

    performance_id: str
    base_revision: int
    target_kind: str
    target_id: str | None
    operation: str
    operation_version: str
    reason: str
    source_fingerprint: str
    seed_stream: str
    parameters: Mapping[str, Any] = field(default_factory=dict)
    mutable_fields: tuple[str, ...] = ()
    changed_dimensions: tuple[str, ...] = ()
    preserved_dimensions: tuple[str, ...] = ()
    candidate_limit: int = 4
    schema_version: int = 1

    def __post_init__(self) -> None:
        if self.schema_version != 1:
            raise ValueError(
                f"unsupported performance action proposal schema version: {self.schema_version}"
            )
        for name in (
            "performance_id",
            "operation",
            "operation_version",
            "reason",
            "seed_stream",
        ):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        object.__setattr__(
            self, "base_revision", _nonnegative_int(
                self.base_revision, "base_revision")
        )
        if self.target_kind not in {
            "performance", "section", "phrase", "role", "motif", "sound_object"
        }:
            raise ValueError(
                f"unsupported proposal target: {self.target_kind}")
        if self.target_kind == "performance":
            if self.target_id is not None:
                object.__setattr__(
                    self, "target_id", _text(self.target_id, "target_id")
                )
        else:
            object.__setattr__(self, "target_id", _text(
                self.target_id, "target_id"))
        object.__setattr__(
            self,
            "source_fingerprint",
            _sha256(self.source_fingerprint, "source fingerprint"),
        )
        object.__setattr__(
            self, "parameters", _json_object(
                self.parameters, "proposal parameters")
        )
        for name in ("mutable_fields", "changed_dimensions", "preserved_dimensions"):
            object.__setattr__(self, name, _unique(getattr(self, name), name))
        conflict = set(self.changed_dimensions) & set(
            self.preserved_dimensions)
        if conflict:
            raise ValueError(
                "proposal dimensions cannot be both changed and preserved: "
                + ", ".join(sorted(conflict))
            )
        if (
            isinstance(self.candidate_limit, bool)
            or not isinstance(self.candidate_limit, int)
            or not 1 <= self.candidate_limit <= 32
        ):
            raise ValueError("candidate_limit must be between 1 and 32")

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "performance_id": self.performance_id,
            "base_revision": self.base_revision,
            "target_kind": self.target_kind,
            "target_id": self.target_id,
            "operation": self.operation,
            "operation_version": self.operation_version,
            "reason": self.reason,
            "source_fingerprint": self.source_fingerprint,
            "seed_stream": self.seed_stream,
            "parameters": dict(self.parameters),
            "mutable_fields": list(self.mutable_fields),
            "changed_dimensions": list(self.changed_dimensions),
            "preserved_dimensions": list(self.preserved_dimensions),
            "candidate_limit": self.candidate_limit,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PerformanceActionProposal":
        record = dict(data)
        for name in ("mutable_fields", "changed_dimensions", "preserved_dimensions"):
            if name in record:
                record[name] = tuple(record[name])
        return cls(**record)


class PerformancePolicyProvider(Protocol):
    """Pure proposal function; providers must never mutate projects or render."""

    profile_id: str
    provider_id: str
    provider_version: str

    def propose_action(
        self,
        brief: Any,
        state: Any,
        snapshot: PerformanceSnapshot,
    ) -> PerformanceActionProposal | None: ...


class PerformancePolicyRegistry:
    """Allow-listed profile-to-policy registry with explicit capability discovery."""

    def __init__(self) -> None:
        self._providers: dict[str, PerformancePolicyProvider] = {}

    def register(
        self,
        provider: PerformancePolicyProvider,
        *,
        replace_existing: bool = False,
    ) -> None:
        profile = str(provider.profile_id).strip().upper()
        if profile not in PERFORMANCE_PROFILES:
            raise ValueError(
                f"unknown performance policy profile: {profile!r}")
        if profile in self._providers and not replace_existing:
            raise ValueError(
                f"performance policy profile already registered: {profile}")
        provider_id = _text(provider.provider_id, "provider_id")
        provider_version = _text(provider.provider_version, "provider_version")
        if not provider_id or not provider_version:
            raise ValueError(
                "performance policy provider identity is incomplete")
        self._providers[profile] = provider

    def resolve(self, profile_id: str) -> PerformancePolicyProvider:
        profile = str(profile_id).strip().upper()
        provider = self._providers.get(profile)
        if provider is None:
            raise PerformancePolicyUnavailableError(
                f"performance policy provider unavailable for profile {profile!r}"
            )
        return provider

    def available_profiles(self) -> tuple[str, ...]:
        return tuple(sorted(self._providers))
