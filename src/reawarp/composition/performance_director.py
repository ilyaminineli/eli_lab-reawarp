"""Deterministic, permission-aware compiler for performance policy proposals."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from reawarp.composition.performance import (
    PerformanceBrief,
    PerformanceDecision,
    PerformanceState,
)
from reawarp.composition.performance_providers import (
    PerformanceActionProposal,
    PerformancePolicyRegistry,
    PerformancePolicyUnavailableError,
    PerformanceSnapshot,
)
from reawarp.core.random_streams import derive_seed


class PerformanceDirector:
    """Validates a policy proposal and compiles it into an auditable decision.

    The director contains no musical profile policy. Those policies are injected
    by a registered provider; the director enforces production invariants only.
    """

    def __init__(self, registry: PerformancePolicyRegistry | None = None) -> None:
        self.registry = registry or PerformancePolicyRegistry()

    @property
    def available_profiles(self) -> tuple[str, ...]:
        return self.registry.available_profiles()

    def next_decision(
        self,
        brief: PerformanceBrief,
        state: PerformanceState,
        snapshot: PerformanceSnapshot,
    ) -> PerformanceDecision | None:
        if not isinstance(brief, PerformanceBrief):
            raise TypeError("brief must be a PerformanceBrief")
        if not isinstance(state, PerformanceState):
            raise TypeError("state must be a PerformanceState")
        if not isinstance(snapshot, PerformanceSnapshot):
            raise TypeError("snapshot must be a PerformanceSnapshot")
        if brief.performance_id != state.performance_id or state.performance_id != snapshot.performance_id:
            raise ValueError(
                "performance brief, state and snapshot IDs do not match")
        if state.status in {"completed", "cancelled", "failed"}:
            raise ValueError(
                f"cannot make a decision for a {state.status} performance")
        if snapshot.revision != state.revision:
            raise ValueError(
                "stale snapshot revision does not match performance state revision"
            )
        if (
            state.project_fingerprint is not None
            and state.project_fingerprint != snapshot.project_fingerprint
        ):
            raise ValueError("snapshot project fingerprint is stale")
        if (
            brief.source_mode == "from_material"
            and state.source_project_fingerprint != brief.source_project_fingerprint
        ):
            raise ValueError(
                "performance state source fingerprint does not match its brief"
            )
        if state.decision_index >= brief.max_decisions:
            raise ValueError("performance decision budget is exhausted")

        provider = self.registry.resolve(brief.profile)
        # Do not give provider code references to caller-owned nested dictionaries.
        detached_brief = PerformanceBrief.from_dict(brief.to_dict())
        detached_state = PerformanceState.from_dict(state.to_dict())
        detached_snapshot = PerformanceSnapshot.from_dict(snapshot.to_dict())
        proposal = provider.propose_action(
            detached_brief, detached_state, detached_snapshot
        )
        if proposal is None:
            return None
        if not isinstance(proposal, PerformanceActionProposal):
            raise TypeError(
                "performance policy provider must return PerformanceActionProposal or None"
            )
        self._validate_proposal(brief, state, snapshot, proposal)

        seed = derive_seed(brief.seed, proposal.seed_stream)
        index = state.decision_index + 1
        action_material = {
            "performance_id": brief.performance_id,
            "decision_index": index,
            "profile": brief.profile,
            "provider_id": provider.provider_id,
            "provider_version": provider.provider_version,
            "source_fingerprint": proposal.source_fingerprint,
            "operation": proposal.operation,
            "operation_version": proposal.operation_version,
            "target_kind": proposal.target_kind,
            "target_id": proposal.target_id,
            "seed_stream": proposal.seed_stream,
            "seed": seed,
        }
        action_id = hashlib.sha256(
            json.dumps(
                action_material,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()[:24]
        return PerformanceDecision(
            performance_id=brief.performance_id,
            action_id=action_id,
            decision_index=index,
            target_kind=proposal.target_kind,
            target_id=proposal.target_id,
            operation=proposal.operation,
            operation_version=proposal.operation_version,
            reason=proposal.reason,
            source_revision=state.revision,
            source_fingerprint=proposal.source_fingerprint,
            parameters=dict(proposal.parameters),
            seed_stream=proposal.seed_stream,
            seed=seed,
            mutable_fields=proposal.mutable_fields,
            changed_dimensions=proposal.changed_dimensions,
            preserved_dimensions=proposal.preserved_dimensions,
            outcome="proposed",
        )

    @staticmethod
    def _validate_proposal(
        brief: PerformanceBrief,
        state: PerformanceState,
        snapshot: PerformanceSnapshot,
        proposal: PerformanceActionProposal,
    ) -> None:
        if proposal.performance_id != brief.performance_id:
            raise ValueError(
                "policy proposal belongs to a different performance")
        if proposal.base_revision != state.revision:
            raise ValueError(
                "policy proposal was made against a stale revision")
        if proposal.source_fingerprint != snapshot.project_fingerprint:
            raise ValueError("policy proposal source fingerprint is stale")
        if not proposal.seed_stream.startswith("performance/"):
            raise ValueError(
                "policy proposal seed_stream must be namespaced under performance/"
            )
        operation_key = f"{proposal.operation}@{proposal.operation_version}"
        if operation_key not in snapshot.available_operations:
            raise ValueError(
                f"policy operation {operation_key!r} is not available in this snapshot"
            )

        target = proposal.target_id
        if proposal.target_kind == "performance":
            if target not in {None, brief.performance_id}:
                raise ValueError(
                    "performance-wide proposal has an invalid target")
        elif proposal.target_kind == "section":
            if target not in snapshot.section_ids:
                raise ValueError(
                    f"unknown performance section target: {target}")
        elif proposal.target_kind == "phrase":
            if target not in snapshot.phrase_ids:
                raise ValueError(
                    f"unknown performance phrase target: {target}")
            if target in set(brief.frozen_phrase_ids) | set(state.frozen_phrase_ids):
                raise ValueError(
                    f"cannot propose a mutation for frozen phrase {target!r}")
        elif proposal.target_kind == "role":
            if target not in brief.output_roles or target not in snapshot.active_roles:
                raise ValueError(
                    f"performance role is not active or enabled: {target}")
            if target in set(brief.locked_roles) | set(state.locked_roles):
                raise ValueError(f"cannot mutate locked role {target!r}")
        elif proposal.target_kind == "motif":
            if target not in snapshot.active_motif_ids:
                raise ValueError(f"unknown active motif target: {target}")
            pinned = set(brief.pinned_motif_ids) | set(state.pinned_motif_ids)
            if target in pinned:
                if "motif_identity" in proposal.changed_dimensions:
                    raise ValueError(
                        f"cannot alter pinned motif identity {target!r}")
                if "motif_identity" not in proposal.preserved_dimensions:
                    raise ValueError(
                        f"pinned motif identity must be explicitly preserved for {target!r}"
                    )
        elif proposal.target_kind == "sound_object":
            if target not in snapshot.active_sound_object_ids:
                raise ValueError(
                    f"unknown active sound-object target: {target}")
