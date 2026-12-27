"""Production facade for Score-native rhythm mutation providers (M44).

This module owns immutable inputs, scope/lock validation, exact Score invariants,
provider versioning and reproducible candidate provenance. It intentionally
contains no rhythmic algorithms: chemistry providers plug into the registry.
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field, replace
from fractions import Fraction
from typing import Any, Mapping, Protocol

from reawarp.composition.phrases import PhrasePlan
from reawarp.score.model import Score


class UnknownRhythmProviderError(KeyError):
    """Raised when a requested Score mutation provider is not registered."""


def _text(value: Any, name: str) -> str:
    result = str(value).strip()
    if not result:
        raise ValueError(f"{name} cannot be empty")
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
            f"{name} must contain finite JSON-compatible data"
        ) from exc


def _unique(values: Any, name: str) -> tuple[str, ...]:
    result = tuple(_text(item, name) for item in values)
    if len(result) != len(set(result)):
        raise ValueError(f"{name} values must be unique")
    return result


def score_fingerprint(score: Score) -> str:
    """Canonical Score fingerprint aligned with M28 stale-candidate semantics."""
    payload = score.to_dict()
    metadata = dict(payload.get("metadata", {}))
    metadata.pop("performance", None)
    metadata.pop("render_provenance", None)
    payload["metadata"] = metadata
    encoded = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True, slots=True)
class RhythmMutationSpec:
    """Bounded, phrase-scoped request passed to a musical algorithm provider."""

    algorithm_id: str
    algorithm_version: str
    phrase_id: str
    target_roles: tuple[str, ...]
    seed: int
    expected_source_fingerprint: str | None = None
    locked_roles: tuple[str, ...] = ()
    frozen_phrase_ids: tuple[str, ...] = ()
    protected_event_ids: tuple[str, ...] = ()
    max_event_count: int = 4096
    parameters: Mapping[str, Any] = None  # type: ignore[assignment]
    schema_version: int = 1

    def __post_init__(self) -> None:
        if self.schema_version != 1:
            raise ValueError(
                f"unsupported rhythm mutation spec schema version: {self.schema_version}"
            )
        for name in ("algorithm_id", "algorithm_version", "phrase_id"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        for name in ("target_roles", "locked_roles", "frozen_phrase_ids", "protected_event_ids"):
            object.__setattr__(self, name, _unique(getattr(self, name), name))
        if not self.target_roles:
            raise ValueError("rhythm mutation target_roles cannot be empty")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int) or self.seed < 0:
            raise ValueError(
                "rhythm mutation seed must be a non-negative integer")
        if (
            isinstance(self.max_event_count, bool)
            or not isinstance(self.max_event_count, int)
            or not 1 <= self.max_event_count <= 100_000
        ):
            raise ValueError("max_event_count must be between 1 and 100000")
        if self.expected_source_fingerprint is not None:
            value = str(self.expected_source_fingerprint).casefold()
            if len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value):
                raise ValueError("expected source fingerprint must be SHA-256")
            object.__setattr__(self, "expected_source_fingerprint", value)
        object.__setattr__(
            self, "parameters", _json_object(
                self.parameters or {}, "mutation parameters")
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "algorithm_id": self.algorithm_id,
            "algorithm_version": self.algorithm_version,
            "phrase_id": self.phrase_id,
            "target_roles": list(self.target_roles),
            "seed": self.seed,
            "expected_source_fingerprint": self.expected_source_fingerprint,
            "locked_roles": list(self.locked_roles),
            "frozen_phrase_ids": list(self.frozen_phrase_ids),
            "protected_event_ids": list(self.protected_event_ids),
            "max_event_count": self.max_event_count,
            "parameters": dict(self.parameters),
        }


class RhythmMutationProvider(Protocol):
    """A pure Score-to-Score algorithm adapter supplied by the chemistry branch."""

    algorithm_id: str
    algorithm_version: str

    def mutate(
        self,
        score: Score,
        spec: RhythmMutationSpec,
        cancel_event: Any | None = None,
    ) -> Score: ...


class RhythmEvolutionRegistry:
    """Versioned allow-list of symbolic rhythm mutation providers."""

    def __init__(self) -> None:
        self._providers: dict[str, RhythmMutationProvider] = {}

    def register(self, provider: RhythmMutationProvider) -> None:
        algorithm_id = _text(provider.algorithm_id, "algorithm_id")
        version = _text(provider.algorithm_version, "algorithm_version")
        key = f"{algorithm_id}@{version}"
        if key in self._providers:
            raise ValueError(
                f"rhythm mutation provider already registered: {key}")
        self._providers[key] = provider

    def resolve(self, algorithm_id: str, algorithm_version: str) -> RhythmMutationProvider:
        key = f"{str(algorithm_id).strip()}@{str(algorithm_version).strip()}"
        provider = self._providers.get(key)
        if provider is None:
            raise UnknownRhythmProviderError(
                f"unknown rhythm mutation provider: {key}"
            )
        return provider

    def available_algorithms(self) -> tuple[str, ...]:
        return tuple(sorted(self._providers))


@dataclass(frozen=True, slots=True)
class RhythmMutationCandidate:
    """Detached Score proposal with exact changed/preserved event lineage."""

    candidate_id: str
    algorithm_id: str
    algorithm_version: str
    phrase_id: str
    seed: int
    source_fingerprint: str
    candidate_fingerprint: str
    output_score: Score
    target_roles: tuple[str, ...]
    changed_event_ids: tuple[str, ...]
    preserved_event_ids: tuple[str, ...]
    diagnostics: Mapping[str, Any]
    lineage: Mapping[str, Any]
    recipe: Mapping[str, Any] = field(default_factory=dict)
    provider_diagnostics: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in (
            "candidate_id", "algorithm_id", "algorithm_version", "phrase_id",
            "source_fingerprint", "candidate_fingerprint",
        ):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if not isinstance(self.output_score, Score):
            raise TypeError("rhythm candidate output_score must be a Score")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int) or self.seed < 0:
            raise ValueError("rhythm candidate seed must be non-negative")
        object.__setattr__(self, "target_roles", _unique(
            self.target_roles, "target roles"))
        object.__setattr__(
            self, "changed_event_ids", _unique(
                self.changed_event_ids, "changed event IDs")
        )
        object.__setattr__(
            self, "preserved_event_ids", _unique(
                self.preserved_event_ids, "preserved event IDs")
        )
        if set(self.changed_event_ids) & set(self.preserved_event_ids):
            raise ValueError("changed and preserved event IDs cannot overlap")
        object.__setattr__(self, "diagnostics", _json_object(
            self.diagnostics, "diagnostics"))
        object.__setattr__(
            self, "lineage", _json_object(self.lineage, "lineage"))
        object.__setattr__(self, "recipe", _json_object(
            self.recipe, "provider recipe"))
        object.__setattr__(
            self,
            "provider_diagnostics",
            _json_object(self.provider_diagnostics, "provider diagnostics"),
        )

    def to_dict(self, *, include_score: bool = False) -> dict[str, Any]:
        payload = {
            "candidate_id": self.candidate_id,
            "algorithm_id": self.algorithm_id,
            "algorithm_version": self.algorithm_version,
            "phrase_id": self.phrase_id,
            "seed": self.seed,
            "source_fingerprint": self.source_fingerprint,
            "candidate_fingerprint": self.candidate_fingerprint,
            "target_roles": list(self.target_roles),
            "changed_event_ids": list(self.changed_event_ids),
            "preserved_event_ids": list(self.preserved_event_ids),
            "diagnostics": dict(self.diagnostics),
            "lineage": dict(self.lineage),
            "recipe": dict(self.recipe),
            "provider_diagnostics": dict(self.provider_diagnostics),
        }
        if include_score:
            payload["output_score"] = self.output_score.to_dict()
        return payload


class RhythmEvolutionService:
    """Validate provider results before making them available to M45/M28."""

    def __init__(self, registry: RhythmEvolutionRegistry | None = None) -> None:
        self.registry = registry or RhythmEvolutionRegistry()

    def propose(
        self,
        source_score: Score,
        spec: RhythmMutationSpec,
        *,
        cancel_event: Any | None = None,
    ) -> RhythmMutationCandidate:
        if not isinstance(source_score, Score):
            raise TypeError("rhythm mutation source must be a Score")
        if not isinstance(spec, RhythmMutationSpec):
            raise TypeError(
                "rhythm mutation spec must be a RhythmMutationSpec")
        self._check_cancel(cancel_event, "start")
        source_payload = source_score.to_dict()
        source_fingerprint = score_fingerprint(source_score)
        if (
            spec.expected_source_fingerprint is not None
            and spec.expected_source_fingerprint != source_fingerprint
        ):
            raise ValueError("rhythm mutation source fingerprint is stale")

        phrase_plan = PhrasePlan.from_score(source_score)
        phrase = next(
            (item for item in phrase_plan.phrases if item.phrase_id == spec.phrase_id),
            None,
        )
        if phrase is None:
            raise KeyError(f"unknown rhythm mutation phrase: {spec.phrase_id}")
        frozen = set(spec.frozen_phrase_ids)
        frozen.update(source_score.metadata.get(
            "m28_phrase_freezes", {}).keys())
        if spec.phrase_id in frozen:
            raise ValueError(f"cannot mutate frozen phrase {spec.phrase_id!r}")
        locked = set(spec.locked_roles)
        forbidden = set(spec.target_roles) & locked
        if forbidden:
            raise ValueError("cannot mutate locked role(s): " +
                             ", ".join(sorted(forbidden)))
        if not set(spec.target_roles).issubset(set(phrase.roles)):
            raise ValueError(
                "target roles must be declared by the target phrase")

        phrase_event_ids = set(phrase.event_ids)
        source_events = {item.event_id: item for item in source_score.events}
        phrase_role_event_ids = {
            event_id
            for event_id in phrase_event_ids
            if event_id in source_events
            and source_events[event_id].voice_id in set(spec.target_roles)
        }
        if not phrase_role_event_ids:
            raise ValueError(
                "target phrase contains no events for the selected roles")
        protected = set(spec.protected_event_ids)
        unknown_protected = protected - phrase_role_event_ids
        if unknown_protected:
            raise ValueError(
                "protected event IDs must belong to the selected phrase/roles: "
                + ", ".join(sorted(unknown_protected))
            )
        target_event_ids = phrase_role_event_ids - protected
        if not target_event_ids:
            raise ValueError(
                "target phrase has no mutable events after protected anchors"
            )

        provider = self.registry.resolve(
            spec.algorithm_id, spec.algorithm_version)
        detached_score = Score.from_dict(copy.deepcopy(source_payload))
        output = provider.mutate(detached_score, spec,
                                 cancel_event=cancel_event)
        self._check_cancel(cancel_event, "provider")
        provider_result = {}
        if isinstance(getattr(output, "metadata", None), Mapping):
            provider_result = output.metadata.get("_m44_chemistry_result", {})
        if provider_result is None:
            provider_result = {}
        if not isinstance(provider_result, Mapping):
            raise ValueError(
                "chemistry provider result metadata must be an object")
        provider_recipe = _json_object(
            provider_result.get("recipe", {}), "chemistry provider recipe"
        )
        provider_diagnostics = _json_object(
            provider_result.get("diagnostics", {}),
            "chemistry provider diagnostics",
        )
        if provider_result:
            output_metadata = copy.deepcopy(output.metadata)
            output_metadata.pop("_m44_chemistry_result", None)
            output = replace(output, metadata=output_metadata)
        if score_fingerprint(source_score) != source_fingerprint or source_score.to_dict() != source_payload:
            raise RuntimeError(
                "rhythm mutation provider mutated the source Score")
        if not isinstance(output, Score):
            raise TypeError("rhythm mutation provider must return a Score")
        if output is source_score or output is detached_score:
            raise ValueError(
                "rhythm mutation provider must return a detached Score")
        if len(output.events) > spec.max_event_count:
            raise ValueError(
                f"rhythm mutation event budget exceeded: {len(output.events)} > {spec.max_event_count}"
            )

        self._validate_score_structure(source_score, output)
        output_events = {item.event_id: item for item in output.events}
        source_events = {item.event_id: item for item in source_score.events}
        target_phrase_ids = phrase_event_ids
        target_role_set = set(spec.target_roles)

        # Events outside the target phrase/role remain byte-for-byte identical.
        protected_ids = set(source_events) - target_event_ids
        for event_id in protected_ids:
            original = source_events[event_id]
            current = output_events.get(event_id)
            if current is None or current.to_dict() != original.to_dict():
                raise ValueError(
                    f"rhythm mutation changed event {event_id!r} outside target phrase/role"
                )

        changed_ids = set()
        preserved_ids = set()
        for event_id, original in source_events.items():
            current = output_events.get(event_id)
            if current is not None and current.to_dict() == original.to_dict():
                preserved_ids.add(event_id)
            else:
                changed_ids.add(event_id)
        changed_ids.update(set(output_events) - set(source_events))

        # A new/replaced event must remain in the exact target role and phrase.
        for event_id in (set(output_events) - set(source_events)):
            event = output_events[event_id]
            if event.voice_id not in target_role_set:
                raise ValueError(
                    f"new rhythm event {event_id!r} uses a role outside target phrase"
                )
            if (
                event.onset_beats < phrase.start_beats
                or event.end_beats > phrase.end_beats
            ):
                raise ValueError(
                    f"new rhythm event {event_id!r} falls outside target phrase"
                )
        for event_id in target_event_ids & set(output_events):
            event = output_events[event_id]
            if event.voice_id not in target_role_set:
                raise ValueError(
                    f"changed rhythm event {event_id!r} escaped the target role"
                )
            if (
                event.onset_beats < phrase.start_beats
                or event.end_beats > phrase.end_beats
            ):
                raise ValueError(
                    f"changed rhythm event {event_id!r} falls outside target phrase"
                )
            if not isinstance(event.onset_beats, Fraction) or not isinstance(
                event.duration_beats, Fraction
            ):
                raise ValueError(
                    f"rhythm event {event_id!r} lost exact rational timing"
                )

        # The provider may transform event content, but may not rewrite the
        # Score's meter/tempo/tuning/automation/planning structures.
        # Rebuild target phrase membership from the provider's actual event
        # output. This allows legitimate fragmentation/dropout operations to
        # remove target events without requiring chemistry to rewrite M28
        # metadata or compromise the canonical phrase identity.
        resulting_phrase_ids = tuple(
            event.event_id
            for event in output.events
            if event.event_id in phrase_event_ids
            or (
                event.event_id not in source_events
                and event.voice_id in target_role_set
                and phrase.start_beats <= event.onset_beats
                and event.end_beats <= phrase.end_beats
            )
        )
        updated_phrases = tuple(
            replace(item, event_ids=resulting_phrase_ids)
            if item.phrase_id == spec.phrase_id else item
            for item in phrase_plan.phrases
        )
        updated_plan = PhrasePlan(
            phrases=updated_phrases,
            motif_families=phrase_plan.motif_families,
        )
        metadata = copy.deepcopy(source_score.metadata)
        updated_score = replace(output, metadata=metadata)
        updated_score = updated_plan.attach_to_score(updated_score)
        try:
            validated_plan = PhrasePlan.from_score(updated_score)
        except (TypeError, ValueError, KeyError) as exc:
            raise ValueError(
                f"candidate phrase plan is invalid after membership rebuild: {exc}"
            ) from exc
        validated_phrase = next(
            (
                item for item in validated_plan.phrases
                if item.phrase_id == spec.phrase_id
            ),
            None,
        )
        if validated_phrase is None or (
            validated_phrase.start_beats != phrase.start_beats
            or validated_phrase.end_beats != phrase.end_beats
            or validated_phrase.roles != phrase.roles
            or validated_phrase.motif_ids != phrase.motif_ids
        ):
            raise ValueError(
                "rhythm mutation changed protected phrase identity or boundaries"
            )

        mutation_record = {
            "schema_version": 1,
            "candidate_id": "",
            "algorithm_id": spec.algorithm_id,
            "algorithm_version": spec.algorithm_version,
            "phrase_id": spec.phrase_id,
            "target_roles": list(spec.target_roles),
            "seed": spec.seed,
            "source_fingerprint": source_fingerprint,
            "changed_event_ids": sorted(changed_ids),
            "preserved_event_ids": sorted(preserved_ids),
            "parameters": dict(spec.parameters),
            "recipe": provider_recipe,
            "provider_diagnostics": provider_diagnostics,
        }
        metadata = copy.deepcopy(updated_score.metadata)
        metadata["m44_rhythm_evolution"] = mutation_record
        updated_score = replace(updated_score, metadata=metadata)
        candidate_fingerprint = score_fingerprint(updated_score)
        candidate_material = {
            "source": source_fingerprint,
            "candidate": candidate_fingerprint,
            "algorithm": spec.algorithm_id,
            "version": spec.algorithm_version,
            "seed": spec.seed,
            "phrase": spec.phrase_id,
            "roles": list(spec.target_roles),
            "parameters": dict(spec.parameters),
            "recipe": provider_recipe,
        }
        candidate_id = hashlib.sha256(
            json.dumps(
                candidate_material,
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()[:24]
        metadata = copy.deepcopy(updated_score.metadata)
        record = dict(metadata["m44_rhythm_evolution"])
        record["candidate_id"] = candidate_id
        metadata["m44_rhythm_evolution"] = record
        updated_score = replace(updated_score, metadata=metadata)

        return RhythmMutationCandidate(
            candidate_id=candidate_id,
            algorithm_id=spec.algorithm_id,
            algorithm_version=spec.algorithm_version,
            phrase_id=spec.phrase_id,
            seed=spec.seed,
            source_fingerprint=source_fingerprint,
            candidate_fingerprint=score_fingerprint(updated_score),
            output_score=updated_score,
            target_roles=spec.target_roles,
            changed_event_ids=tuple(sorted(changed_ids)),
            preserved_event_ids=tuple(sorted(preserved_ids)),
            diagnostics={
                "source_event_count": len(source_score.events),
                "candidate_event_count": len(updated_score.events),
                "changed_event_count": len(changed_ids),
                "preserved_event_count": len(preserved_ids),
            },
            lineage={
                "seed_stream": f"m44/{spec.algorithm_id}/{spec.phrase_id}/{spec.seed}",
                "source_fingerprint": source_fingerprint,
                "candidate_fingerprint": score_fingerprint(updated_score),
                "target_phrase": spec.phrase_id,
                "target_roles": list(spec.target_roles),
                "provider_version": spec.algorithm_version,
                "recipe_id": provider_recipe.get("recipe_id"),
            },
            recipe=provider_recipe,
            provider_diagnostics=provider_diagnostics,
        )

    @staticmethod
    def _check_cancel(cancel_event: Any | None, boundary: str) -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise RuntimeError(f"rhythm mutation cancelled at {boundary}")

    @staticmethod
    def _validate_score_structure(source: Score, candidate: Score) -> None:
        source_payload = source.to_dict()
        candidate_payload = candidate.to_dict()
        for payload in (source_payload, candidate_payload):
            payload.pop("events", None)
            payload.pop("metadata", None)
        if source_payload != candidate_payload:
            raise ValueError(
                "rhythm mutation changed protected Score structure (tempo, meter, tuning or automation)"
            )
        source_metadata = copy.deepcopy(source.metadata)
        candidate_metadata = copy.deepcopy(candidate.metadata)
        for metadata in (source_metadata, candidate_metadata):
            for key in (
                "m28_phrase_plan",
                "m28_phrase_plan_fingerprint",
                "m44_rhythm_evolution",
                "_m44_chemistry_result",
            ):
                metadata.pop(key, None)
        if source_metadata != candidate_metadata:
            raise ValueError(
                "rhythm mutation changed unrelated Score metadata"
            )
