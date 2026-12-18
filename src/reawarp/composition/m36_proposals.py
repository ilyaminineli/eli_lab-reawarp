"""M36 deterministic creative proposal and approval transactions.

The kernel is deliberately small: it wraps the existing M28 phrase candidate
engine and Score freeze/branch/restore operations. It never mutates an active
project; callers receive a detached Score and must explicitly persist/apply it.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

from reawarp.composition.phrases import (
    PhraseCandidate,
    build_phrase_candidate_batch,
    freeze_phrase_candidate,
    restore_phrase_base,
)
from reawarp.score.model import Score

PROPOSAL_SCHEMA_VERSION = 1
PROPOSAL_FORMAT = "eli_lab_reawarp_creative_proposal"
PROPOSAL_STATES = frozenset({"proposed", "approved", "rejected", "applied", "restored"})


def score_fingerprint(score: Score) -> str:
    """Stable content fingerprint excluding volatile render-only metadata."""
    payload = score.to_dict()
    metadata = dict(payload.get("metadata", {}))
    metadata.pop("performance", None)
    metadata.pop("render_provenance", None)
    payload["metadata"] = metadata
    encoded = json.dumps(
        payload, sort_keys=True, ensure_ascii=False,
        separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _digest(value: Any) -> str:
    raw = json.dumps(
        value, sort_keys=True, ensure_ascii=False,
        separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _json_copy(value: Any, field: str) -> Any:
    try:
        return json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be finite JSON-compatible data") from exc




# M36-A2 authored-context contracts are intentionally distinct from M28's
# measurable motif feature vocabulary. They record creator intent and
# permissions; they do not infer an object's identity from analysis.
AUTHORED_CONTRACT_SCHEMA_VERSION = 1
AUTHORED_VALUE_STATES = frozenset(
    {"specified", "unknown", "declined", "not_applicable"}
)
IDENTITY_PERMISSIONS = frozenset(
    {"preserve", "may_vary", "optional", "may_break", "unspecified"}
)
INTERPRETATION_AUTHOR_KINDS = frozenset(
    {"creator", "human_reviewer", "rule_provider", "model_provider", "unknown"}
)


def _required_text(value: Any, field_name: str) -> str:
    result = str(value).strip()
    if not result:
        raise ValueError(f"{field_name} cannot be empty")
    return result


@dataclass(frozen=True, slots=True)
class AuthoredValue:
    """A value with an explicit epistemic state; missing is never guessed."""

    state: str = "unknown"
    value: Any = None
    note: str = ""

    def __post_init__(self) -> None:
        if self.state not in AUTHORED_VALUE_STATES:
            raise ValueError(
                "authored value state must be one of "
                + ", ".join(sorted(AUTHORED_VALUE_STATES))
            )
        if self.state == "specified":
            if self.value is None:
                raise ValueError("specified authored values require a value")
            object.__setattr__(self, "value", _json_copy(self.value, "authored value"))
        elif self.value is not None:
            raise ValueError(
                f"{self.state} authored values must not carry an inferred value"
            )
        object.__setattr__(self, "note", str(self.note).strip())

    @classmethod
    def specified(cls, value: Any, *, note: str = "") -> "AuthoredValue":
        return cls(state="specified", value=value, note=note)

    @classmethod
    def unknown(cls, *, note: str = "") -> "AuthoredValue":
        return cls(state="unknown", note=note)

    @classmethod
    def declined(cls, *, note: str = "") -> "AuthoredValue":
        return cls(state="declined", note=note)

    @classmethod
    def not_applicable(cls, *, note: str = "") -> "AuthoredValue":
        return cls(state="not_applicable", note=note)

    def to_dict(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "value": _json_copy(self.value, "authored value"),
            "note": self.note,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "AuthoredValue":
        return cls(
            state=str(data.get("state", "unknown")),
            value=data.get("value"),
            note=str(data.get("note", "")),
        )


@dataclass(frozen=True, slots=True)
class AuthoredIntent:
    """Creator-authored purpose and boundaries for one work or experiment."""

    intent_id: str
    work_ref: str
    statement: AuthoredValue = field(default_factory=AuthoredValue.unknown)
    context: AuthoredValue = field(default_factory=AuthoredValue.unknown)
    desired_effects: tuple[AuthoredValue, ...] = ()
    constraints: Mapping[str, AuthoredValue] = field(default_factory=dict)
    authored_by: str = "creator"
    schema_version: int = AUTHORED_CONTRACT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "intent_id", _required_text(self.intent_id, "intent_id"))
        object.__setattr__(self, "work_ref", _required_text(self.work_ref, "work_ref"))
        if self.schema_version != AUTHORED_CONTRACT_SCHEMA_VERSION:
            raise ValueError("unsupported authored-intent schema version")
        statement = self.statement
        if isinstance(statement, Mapping):
            statement = AuthoredValue.from_dict(statement)
        if not isinstance(statement, AuthoredValue):
            raise TypeError("intent statement must be an AuthoredValue")
        context = self.context
        if isinstance(context, Mapping):
            context = AuthoredValue.from_dict(context)
        if not isinstance(context, AuthoredValue):
            raise TypeError("intent context must be an AuthoredValue")
        effects = tuple(
            item if isinstance(item, AuthoredValue) else AuthoredValue.from_dict(item)
            for item in self.desired_effects
        )
        constraints: dict[str, AuthoredValue] = {}
        for key, value in dict(self.constraints).items():
            field_name = _required_text(key, "intent constraint name")
            constraints[field_name] = (
                value if isinstance(value, AuthoredValue)
                else AuthoredValue.from_dict(value)
            )
        object.__setattr__(self, "statement", statement)
        object.__setattr__(self, "context", context)
        object.__setattr__(self, "desired_effects", effects)
        object.__setattr__(self, "constraints", constraints)
        object.__setattr__(self, "authored_by", _required_text(self.authored_by, "authored_by"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "intent_id": self.intent_id,
            "work_ref": self.work_ref,
            "statement": self.statement.to_dict(),
            "context": self.context.to_dict(),
            "desired_effects": [item.to_dict() for item in self.desired_effects],
            "constraints": {
                key: value.to_dict() for key, value in self.constraints.items()
            },
            "authored_by": self.authored_by,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "AuthoredIntent":
        return cls(
            schema_version=int(data.get("schema_version", 0)),
            intent_id=str(data.get("intent_id", "")),
            work_ref=str(data.get("work_ref", "")),
            statement=AuthoredValue.from_dict(data.get("statement", {})),
            context=AuthoredValue.from_dict(data.get("context", {})),
            desired_effects=tuple(
                AuthoredValue.from_dict(item)
                for item in data.get("desired_effects", ())
            ),
            constraints={
                key: AuthoredValue.from_dict(value)
                for key, value in dict(data.get("constraints", {})).items()
            },
            authored_by=str(data.get("authored_by", "creator")),
        )


@dataclass(frozen=True, slots=True)
class IdentityDimension:
    """One work-specific identity dimension and its authored mutation policy."""

    dimension_id: str
    authored_value: AuthoredValue = field(default_factory=AuthoredValue.unknown)
    permission: str = "unspecified"
    note: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "dimension_id", _required_text(self.dimension_id, "dimension_id")
        )
        value = self.authored_value
        if isinstance(value, Mapping):
            value = AuthoredValue.from_dict(value)
        if not isinstance(value, AuthoredValue):
            raise TypeError("identity authored_value must be an AuthoredValue")
        if self.permission not in IDENTITY_PERMISSIONS:
            raise ValueError(
                "identity permission must be one of "
                + ", ".join(sorted(IDENTITY_PERMISSIONS))
            )
        object.__setattr__(self, "authored_value", value)
        object.__setattr__(self, "note", str(self.note).strip())

    def to_dict(self) -> dict[str, Any]:
        return {
            "dimension_id": self.dimension_id,
            "authored_value": self.authored_value.to_dict(),
            "permission": self.permission,
            "note": self.note,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "IdentityDimension":
        return cls(
            dimension_id=str(data.get("dimension_id", "")),
            authored_value=AuthoredValue.from_dict(
                data.get("authored_value", {})
            ),
            permission=str(data.get("permission", "unspecified")),
            note=str(data.get("note", "")),
        )


@dataclass(frozen=True, slots=True)
class IdentitySpec:
    """A creator-authored, project-specific identity contract for a material."""

    identity_id: str
    subject_ref: str
    dimensions: tuple[IdentityDimension, ...]
    authored_by: str = "creator"
    schema_version: int = AUTHORED_CONTRACT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "identity_id", _required_text(self.identity_id, "identity_id"))
        object.__setattr__(self, "subject_ref", _required_text(self.subject_ref, "subject_ref"))
        if self.schema_version != AUTHORED_CONTRACT_SCHEMA_VERSION:
            raise ValueError("unsupported identity-spec schema version")
        dimensions = tuple(
            item if isinstance(item, IdentityDimension)
            else IdentityDimension.from_dict(item)
            for item in self.dimensions
        )
        if not dimensions:
            raise ValueError("identity spec requires at least one authored dimension")
        names = [item.dimension_id for item in dimensions]
        if len(names) != len(set(names)):
            raise ValueError("identity dimension IDs must be unique")
        object.__setattr__(self, "dimensions", dimensions)
        object.__setattr__(self, "authored_by", _required_text(self.authored_by, "authored_by"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "identity_id": self.identity_id,
            "subject_ref": self.subject_ref,
            "dimensions": [item.to_dict() for item in self.dimensions],
            "authored_by": self.authored_by,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "IdentitySpec":
        return cls(
            schema_version=int(data.get("schema_version", 0)),
            identity_id=str(data.get("identity_id", "")),
            subject_ref=str(data.get("subject_ref", "")),
            dimensions=tuple(
                IdentityDimension.from_dict(item)
                for item in data.get("dimensions", ())
            ),
            authored_by=str(data.get("authored_by", "creator")),
        )


@dataclass(frozen=True, slots=True)
class RealisationSpec:
    """The current or intended production method, separate from material identity."""

    realisation_id: str
    subject_ref: str
    role: str = "current"
    method: AuthoredValue = field(default_factory=AuthoredValue.unknown)
    provider: AuthoredValue = field(default_factory=AuthoredValue.unknown)
    parameters: Mapping[str, Any] = field(default_factory=dict)
    source_refs: tuple[str, ...] = ()
    authored_by: str = "creator"
    schema_version: int = AUTHORED_CONTRACT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "realisation_id", _required_text(self.realisation_id, "realisation_id")
        )
        object.__setattr__(self, "subject_ref", _required_text(self.subject_ref, "subject_ref"))
        if self.schema_version != AUTHORED_CONTRACT_SCHEMA_VERSION:
            raise ValueError("unsupported realisation-spec schema version")
        if self.role not in {"current", "target", "reference"}:
            raise ValueError("realisation role must be current, target or reference")
        method = self.method if isinstance(self.method, AuthoredValue) else AuthoredValue.from_dict(self.method)
        provider = self.provider if isinstance(self.provider, AuthoredValue) else AuthoredValue.from_dict(self.provider)
        params = _json_copy(dict(self.parameters), "realisation parameters")
        refs = tuple(_required_text(item, "realisation source reference") for item in self.source_refs)
        if len(refs) != len(set(refs)):
            raise ValueError("realisation source references must be unique")
        object.__setattr__(self, "method", method)
        object.__setattr__(self, "provider", provider)
        object.__setattr__(self, "parameters", params)
        object.__setattr__(self, "source_refs", refs)
        object.__setattr__(self, "authored_by", _required_text(self.authored_by, "authored_by"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "realisation_id": self.realisation_id,
            "subject_ref": self.subject_ref,
            "role": self.role,
            "method": self.method.to_dict(),
            "provider": self.provider.to_dict(),
            "parameters": _json_copy(dict(self.parameters), "realisation parameters"),
            "source_refs": list(self.source_refs),
            "authored_by": self.authored_by,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "RealisationSpec":
        return cls(
            schema_version=int(data.get("schema_version", 0)),
            realisation_id=str(data.get("realisation_id", "")),
            subject_ref=str(data.get("subject_ref", "")),
            role=str(data.get("role", "current")),
            method=AuthoredValue.from_dict(data.get("method", {})),
            provider=AuthoredValue.from_dict(data.get("provider", {})),
            parameters=dict(data.get("parameters", {})),
            source_refs=tuple(data.get("source_refs", ())),
            authored_by=str(data.get("authored_by", "creator")),
        )


@dataclass(frozen=True, slots=True)
class ObservationRecord:
    """A contextual measurement or listener observation, never authored intent."""

    observation_id: str
    subject_ref: str
    source_revision: str
    observation_kind: str
    method: str
    findings: Mapping[str, Any] = field(default_factory=dict)
    context: AuthoredValue = field(default_factory=AuthoredValue.unknown)
    uncertainty: Mapping[str, Any] = field(default_factory=dict)
    limitations: tuple[str, ...] = ()
    observed_by: str = "unknown"
    observed_at: str = "unknown"
    schema_version: int = AUTHORED_CONTRACT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        for name in ("observation_id", "subject_ref", "source_revision", "observation_kind", "method"):
            object.__setattr__(self, name, _required_text(getattr(self, name), name))
        if self.schema_version != AUTHORED_CONTRACT_SCHEMA_VERSION:
            raise ValueError("unsupported observation schema version")
        context = self.context
        if isinstance(context, Mapping):
            context = AuthoredValue.from_dict(context)
        if not isinstance(context, AuthoredValue):
            raise TypeError("observation context must be an AuthoredValue")
        object.__setattr__(self, "context", context)
        object.__setattr__(self, "findings", _json_copy(dict(self.findings), "observation findings"))
        object.__setattr__(self, "uncertainty", _json_copy(dict(self.uncertainty), "observation uncertainty"))
        object.__setattr__(self, "limitations", tuple(str(item).strip() for item in self.limitations if str(item).strip()))
        object.__setattr__(self, "observed_by", _required_text(self.observed_by, "observed_by"))
        object.__setattr__(self, "observed_at", _required_text(self.observed_at, "observed_at"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "observation_id": self.observation_id,
            "subject_ref": self.subject_ref,
            "source_revision": self.source_revision,
            "observation_kind": self.observation_kind,
            "method": self.method,
            "findings": _json_copy(dict(self.findings), "observation findings"),
            "context": self.context.to_dict(),
            "uncertainty": _json_copy(dict(self.uncertainty), "observation uncertainty"),
            "limitations": list(self.limitations),
            "observed_by": self.observed_by,
            "observed_at": self.observed_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ObservationRecord":
        return cls(
            schema_version=int(data.get("schema_version", 0)),
            observation_id=str(data.get("observation_id", "")),
            subject_ref=str(data.get("subject_ref", "")),
            source_revision=str(data.get("source_revision", "")),
            observation_kind=str(data.get("observation_kind", "")),
            method=str(data.get("method", "")),
            findings=dict(data.get("findings", {})),
            context=AuthoredValue.from_dict(data.get("context", {})),
            uncertainty=dict(data.get("uncertainty", {})),
            limitations=tuple(data.get("limitations", ())),
            observed_by=str(data.get("observed_by", "unknown")),
            observed_at=str(data.get("observed_at", "unknown")),
        )


@dataclass(frozen=True, slots=True)
class InterpretationRecord:
    """A sourced interpretation with alternatives and explicit uncertainty."""

    interpretation_id: str
    observation_ids: tuple[str, ...]
    statement: AuthoredValue = field(default_factory=AuthoredValue.unknown)
    author_kind: str = "unknown"
    authored_by: str = "unknown"
    context: AuthoredValue = field(default_factory=AuthoredValue.unknown)
    alternatives: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    schema_version: int = AUTHORED_CONTRACT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "interpretation_id", _required_text(self.interpretation_id, "interpretation_id")
        )
        if self.schema_version != AUTHORED_CONTRACT_SCHEMA_VERSION:
            raise ValueError("unsupported interpretation schema version")
        ids = tuple(_required_text(item, "observation reference") for item in self.observation_ids)
        if not ids or len(ids) != len(set(ids)):
            raise ValueError("interpretation requires unique observation references")
        if self.author_kind not in INTERPRETATION_AUTHOR_KINDS:
            raise ValueError("unsupported interpretation author kind")
        statement = self.statement if isinstance(self.statement, AuthoredValue) else AuthoredValue.from_dict(self.statement)
        context = self.context if isinstance(self.context, AuthoredValue) else AuthoredValue.from_dict(self.context)
        object.__setattr__(self, "observation_ids", ids)
        object.__setattr__(self, "statement", statement)
        object.__setattr__(self, "context", context)
        object.__setattr__(self, "authored_by", _required_text(self.authored_by, "authored_by"))
        object.__setattr__(self, "alternatives", tuple(str(item).strip() for item in self.alternatives if str(item).strip()))
        object.__setattr__(self, "limitations", tuple(str(item).strip() for item in self.limitations if str(item).strip()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "interpretation_id": self.interpretation_id,
            "observation_ids": list(self.observation_ids),
            "statement": self.statement.to_dict(),
            "author_kind": self.author_kind,
            "authored_by": self.authored_by,
            "context": self.context.to_dict(),
            "alternatives": list(self.alternatives),
            "limitations": list(self.limitations),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "InterpretationRecord":
        return cls(
            schema_version=int(data.get("schema_version", 0)),
            interpretation_id=str(data.get("interpretation_id", "")),
            observation_ids=tuple(data.get("observation_ids", ())),
            statement=AuthoredValue.from_dict(data.get("statement", {})),
            author_kind=str(data.get("author_kind", "unknown")),
            authored_by=str(data.get("authored_by", "unknown")),
            context=AuthoredValue.from_dict(data.get("context", {})),
            alternatives=tuple(data.get("alternatives", ())),
            limitations=tuple(data.get("limitations", ())),
        )


@dataclass(frozen=True, slots=True)
class IdentityDelta:
    """Explicit classification of candidate changes against one authored spec."""

    changed: tuple[str, ...] = ()
    preserved: tuple[str, ...] = ()
    uncertain: tuple[str, ...] = ()
    explicitly_broken: tuple[str, ...] = ()
    invariant_violations: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_identity_delta(identity: IdentitySpec, transformation: Any) -> IdentityDelta:
    changed_by_operation = set(transformation.changed_dimensions)
    preserved_by_operation = set(transformation.preserved_dimensions)
    changed: list[str] = []
    preserved: list[str] = []
    uncertain: list[str] = []
    explicitly_broken: list[str] = []
    violations: list[str] = []
    for dimension in identity.dimensions:
        name = dimension.dimension_id
        if name in changed_by_operation:
            if dimension.permission == "preserve":
                violations.append(name)
            elif dimension.permission == "may_break":
                explicitly_broken.append(name)
            elif dimension.permission in {"may_vary", "optional"}:
                changed.append(name)
            else:
                uncertain.append(name)
        elif name in preserved_by_operation:
            preserved.append(name)
        else:
            uncertain.append(name)
    return IdentityDelta(
        changed=tuple(changed),
        preserved=tuple(preserved),
        uncertain=tuple(uncertain),
        explicitly_broken=tuple(explicitly_broken),
        invariant_violations=tuple(violations),
    )


@dataclass(frozen=True, slots=True)
class ProposalPolicy:
    """Explicit permissions and resource limits for one phrase proposal."""

    allowed_operations: tuple[str, ...] = ("no_change", "displacement", "re_orchestration")
    max_candidates: int = 1
    max_events: int = 256
    allow_frozen_phrase_branch: bool = False

    def __post_init__(self) -> None:
        operations = tuple(str(item).strip() for item in self.allowed_operations)
        if not operations or any(not item for item in operations):
            raise ValueError("allowed_operations must be non-empty")
        if len(operations) != len(set(operations)):
            raise ValueError("allowed_operations must be unique")
        if isinstance(self.max_candidates, bool) or not 1 <= int(self.max_candidates) <= 4:
            raise ValueError("max_candidates must be between 1 and 4")
        if isinstance(self.max_events, bool) or not 1 <= int(self.max_events) <= 4096:
            raise ValueError("max_events must be between 1 and 4096")
        object.__setattr__(self, "allowed_operations", operations)
        object.__setattr__(self, "max_candidates", int(self.max_candidates))
        object.__setattr__(self, "max_events", int(self.max_events))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ProposalValidation:
    valid: bool
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    source_fingerprint: str
    proposal_fingerprint: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CreativeProposal:
    """Immutable proposal tied to a Score revision and authored creative context."""

    proposal_id: str
    phrase_id: str
    source_fingerprint: str
    candidate: PhraseCandidate
    policy: ProposalPolicy
    created_by: str = "reawarp-rule-provider"
    schema_version: int = PROPOSAL_SCHEMA_VERSION
    authored_intent: AuthoredIntent | None = None
    identity_spec: IdentitySpec | None = None
    realisation: RealisationSpec | None = None
    observations: tuple[ObservationRecord, ...] = ()
    interpretations: tuple[InterpretationRecord, ...] = ()

    def __post_init__(self) -> None:
        for name in ("proposal_id", "phrase_id", "source_fingerprint", "created_by"):
            if not str(getattr(self, name)).strip():
                raise ValueError(f"{name} cannot be empty")
        if self.schema_version != PROPOSAL_SCHEMA_VERSION:
            raise ValueError("unsupported proposal schema version")
        if self.candidate.phrase_id != self.phrase_id:
            raise ValueError("proposal phrase and candidate phrase differ")
        if self.candidate.base_score_fingerprint != self.source_fingerprint:
            raise ValueError("proposal source fingerprint and candidate base differ")
        for name, expected, converter in (
            ("authored_intent", AuthoredIntent, AuthoredIntent.from_dict),
            ("identity_spec", IdentitySpec, IdentitySpec.from_dict),
            ("realisation", RealisationSpec, RealisationSpec.from_dict),
        ):
            value = getattr(self, name)
            if isinstance(value, Mapping):
                value = converter(value)
            if value is not None and not isinstance(value, expected):
                raise TypeError(f"{name} has an unsupported contract type")
            object.__setattr__(self, name, value)
        observations = tuple(
            item if isinstance(item, ObservationRecord)
            else ObservationRecord.from_dict(item)
            for item in self.observations
        )
        observation_ids = [item.observation_id for item in observations]
        if len(observation_ids) != len(set(observation_ids)):
            raise ValueError("proposal observation IDs must be unique")
        interpretations = tuple(
            item if isinstance(item, InterpretationRecord)
            else InterpretationRecord.from_dict(item)
            for item in self.interpretations
        )
        interpretation_ids = [item.interpretation_id for item in interpretations]
        if len(interpretation_ids) != len(set(interpretation_ids)):
            raise ValueError("proposal interpretation IDs must be unique")
        known_observations = set(observation_ids)
        for item in interpretations:
            missing = set(item.observation_ids) - known_observations
            if missing:
                raise ValueError(
                    "interpretation references missing observation(s): "
                    + ", ".join(sorted(missing))
                )
        object.__setattr__(self, "observations", observations)
        object.__setattr__(self, "interpretations", interpretations)

    @property
    def identity_delta(self) -> IdentityDelta | None:
        if self.identity_spec is None:
            return None
        return build_identity_delta(
            self.identity_spec, self.candidate.transformation
        )

    def to_dict(self, *, include_score: bool = False) -> dict[str, Any]:
        return {
            "format": PROPOSAL_FORMAT,
            "schema_version": self.schema_version,
            "proposal_id": self.proposal_id,
            "phrase_id": self.phrase_id,
            "source_fingerprint": self.source_fingerprint,
            "candidate": self.candidate.to_dict(include_score=include_score),
            "policy": self.policy.to_dict(),
            "created_by": self.created_by,
            "authored_context": {
                "schema_version": AUTHORED_CONTRACT_SCHEMA_VERSION,
                "intent": (
                    self.authored_intent.to_dict()
                    if self.authored_intent is not None else None
                ),
                "identity": (
                    self.identity_spec.to_dict()
                    if self.identity_spec is not None else None
                ),
                "realisation": (
                    self.realisation.to_dict()
                    if self.realisation is not None else None
                ),
            },
            "observations": [item.to_dict() for item in self.observations],
            "interpretations": [item.to_dict() for item in self.interpretations],
            "identity_delta": (
                self.identity_delta.to_dict()
                if self.identity_delta is not None else None
            ),
        }


@dataclass(frozen=True, slots=True)
class ProposalDecision:
    proposal_id: str
    decision: str
    source_fingerprint: str
    decided_at: str
    rationale: str = ""
    decided_by: str = "creator"

    def __post_init__(self) -> None:
        if self.decision not in {"approve", "reject"}:
            raise ValueError("decision must be approve or reject")
        for name in ("proposal_id", "source_fingerprint", "decided_at", "decided_by"):
            if not str(getattr(self, name)).strip():
                raise ValueError(f"{name} cannot be empty")
        object.__setattr__(self, "rationale", str(self.rationale).strip())
        object.__setattr__(self, "decided_by", str(self.decided_by).strip())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# The explicit transaction decision is also the public M36 DecisionRecord.
DecisionRecord = ProposalDecision


@dataclass(frozen=True, slots=True)
class ProposalExecution:
    proposal_id: str
    state: str
    source_fingerprint: str
    result_fingerprint: str
    result_score: Score
    provenance: Mapping[str, Any]

    def __post_init__(self) -> None:
        if self.state not in {"applied", "restored"}:
            raise ValueError("execution state must be applied or restored")
        object.__setattr__(self, "provenance", _json_copy(dict(self.provenance), "provenance"))


class CreativeProposalService:
    """Rule-based M36 proposal kernel over existing phrase candidate contracts."""

    def propose_phrase(
        self,
        score: Score,
        phrase_id: str,
        *,
        seed: int | str,
        operation: str,
        policy: ProposalPolicy | None = None,
        proposal_id: str | None = None,
        authored_intent: AuthoredIntent | None = None,
        identity_spec: IdentitySpec | None = None,
        realisation: RealisationSpec | None = None,
        observations: tuple[ObservationRecord, ...] = (),
        interpretations: tuple[InterpretationRecord, ...] = (),
    ) -> CreativeProposal:
        policy = policy or ProposalPolicy(allowed_operations=(operation,))
        if operation not in policy.allowed_operations:
            raise ValueError(f"operation {operation!r} is not permitted by proposal policy")
        if len(score.events) > policy.max_events:
            raise ValueError("Score exceeds proposal event resource bound")
        batch = build_phrase_candidate_batch(
            score, phrase_id, count=1, root_seed=seed, operations=(operation,),
        )
        candidate = batch.candidates[0]
        identity = proposal_id or "proposal-" + _digest({
            "source": batch.base_score_fingerprint,
            "phrase": phrase_id,
            "seed": candidate.seed,
            "operation": operation,
        })[:20]
        return CreativeProposal(
            proposal_id=identity,
            phrase_id=phrase_id,
            source_fingerprint=batch.base_score_fingerprint,
            candidate=candidate,
            policy=policy,
            authored_intent=authored_intent,
            identity_spec=identity_spec,
            realisation=realisation,
            observations=observations,
            interpretations=interpretations,
        )

    def validate(
        self,
        score: Score,
        proposal: CreativeProposal,
        *,
        mutation_allowed: bool = True,
    ) -> ProposalValidation:
        errors: list[str] = []
        warnings: list[str] = []
        current = score_fingerprint(score)
        if not mutation_allowed:
            errors.append("mutation permission is not granted")
        if current != proposal.source_fingerprint:
            errors.append("proposal source revision is stale")
        if proposal.candidate.base_score_fingerprint != proposal.source_fingerprint:
            errors.append("candidate source fingerprint does not match proposal")
        if proposal.candidate.phrase_id != proposal.phrase_id:
            errors.append("candidate targets a different phrase")
        if proposal.candidate.operation not in proposal.policy.allowed_operations:
            errors.append("candidate operation is not permitted")
        if len(score.events) > proposal.policy.max_events:
            errors.append("Score exceeds proposal event resource bound")
        candidate_events = proposal.candidate.candidate_score.events
        if len(candidate_events) > proposal.policy.max_events:
            errors.append("candidate Score exceeds proposal event resource bound")
        base_by_id = {event.event_id: event.to_dict() for event in score.events}
        target_ids = set(proposal.candidate.target_event_ids)
        candidate_by_id = {
            event.event_id: event.to_dict()
            for event in candidate_events if event.event_id not in target_ids
        }
        unrelated = {
            event_id: event for event_id, event in base_by_id.items()
            if event_id not in set(proposal.candidate.source_event_ids)
        }
        if unrelated != candidate_by_id:
            errors.append("candidate changes events outside the target phrase")
        if not proposal.candidate.target_event_ids:
            warnings.append("proposal contains no target events")
        identity_delta = proposal.identity_delta
        if identity_delta is not None:
            if identity_delta.invariant_violations:
                errors.append(
                    "proposal changes creator-marked identity invariant(s): "
                    + ", ".join(identity_delta.invariant_violations)
                )
            if identity_delta.uncertain:
                warnings.append(
                    "identity effect is uncertain for dimension(s): "
                    + ", ".join(identity_delta.uncertain)
                )
        for observation in proposal.observations:
            if observation.source_revision != current:
                warnings.append(
                    "observation "
                    + observation.observation_id
                    + " refers to a different Score revision"
                )
        proposal_fp = _digest(proposal.to_dict())
        return ProposalValidation(
            valid=not errors,
            errors=tuple(errors),
            warnings=tuple(warnings),
            source_fingerprint=current,
            proposal_fingerprint=proposal_fp,
        )

    def decide(
        self,
        score: Score,
        proposal: CreativeProposal,
        *,
        decision: str,
        decided_at: str,
        rationale: str = "",
        mutation_allowed: bool = True,
        decided_by: str = "creator",
    ) -> ProposalDecision:
        validation = self.validate(score, proposal, mutation_allowed=mutation_allowed)
        if not validation.valid:
            raise ValueError("proposal cannot be decided: " + "; ".join(validation.errors))
        return ProposalDecision(
            proposal_id=proposal.proposal_id,
            decision=decision,
            source_fingerprint=validation.source_fingerprint,
            decided_at=decided_at,
            rationale=rationale,
            decided_by=decided_by,
        )

    def apply(
        self,
        score: Score,
        proposal: CreativeProposal,
        decision: ProposalDecision,
    ) -> ProposalExecution:
        validation = self.validate(score, proposal)
        if not validation.valid:
            raise ValueError("proposal cannot execute: " + "; ".join(validation.errors))
        if decision.proposal_id != proposal.proposal_id:
            raise ValueError("decision belongs to another proposal")
        if decision.decision != "approve":
            raise ValueError("only an explicitly approved proposal can execute")
        if decision.source_fingerprint != validation.source_fingerprint:
            raise ValueError("approval is stale for the current Score revision")
        # The canonical Score retains M28's structural freeze/restore lineage
        # only. Full authored intent, review decisions and freeform rationale
        # are persisted by M36ReviewStore in ReawarpProject metadata.
        result, freeze_record = freeze_phrase_candidate(
            score, proposal.candidate, selection_note="",
        )
        # Keep a lightweight proposal reference in M28's structural lineage
        # so a later restore can find the owning project-scoped review.
        metadata = dict(result.metadata)
        freezes = dict(metadata.get("m28_phrase_freezes", {}))
        frozen_record = dict(freezes.get(proposal.phrase_id, {}))
        frozen_record["proposal_id"] = proposal.proposal_id
        freezes[proposal.phrase_id] = frozen_record
        metadata["m28_phrase_freezes"] = freezes
        result = Score.from_dict({**result.to_dict(), "metadata": metadata})
        freeze_record = {**freeze_record, "proposal_id": proposal.proposal_id}
        record = {
            "schema_version": PROPOSAL_SCHEMA_VERSION,
            "proposal_id": proposal.proposal_id,
            "proposal": proposal.to_dict(),
            "decision": decision.to_dict(),
            "freeze": freeze_record,
        }
        return ProposalExecution(
            proposal_id=proposal.proposal_id,
            state="applied",
            source_fingerprint=validation.source_fingerprint,
            result_fingerprint=score_fingerprint(result),
            result_score=result,
            provenance=record,
        )

    def restore(self, score: Score, phrase_id: str, *, rationale: str = "") -> ProposalExecution:
        freeze = score.metadata.get("m28_phrase_freezes", {}).get(phrase_id)
        if not isinstance(freeze, dict):
            raise ValueError(f"phrase {phrase_id!r} is not frozen")
        source_fingerprint = score_fingerprint(score)
        result = restore_phrase_base(score, phrase_id)
        record = {
            "schema_version": PROPOSAL_SCHEMA_VERSION,
            "proposal_id": freeze.get("proposal_id", freeze.get("candidate_id")),
            "state": "restored",
            "phrase_id": phrase_id,
            "source_fingerprint": source_fingerprint,
            "result_fingerprint": score_fingerprint(result),
            "rationale": str(rationale).strip(),
        }
        return ProposalExecution(
            proposal_id=str(freeze.get("proposal_id", freeze.get("candidate_id"))),
            state="restored",
            source_fingerprint=source_fingerprint,
            result_fingerprint=score_fingerprint(result),
            result_score=result,
            provenance=record,
        )
