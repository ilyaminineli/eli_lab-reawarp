"""M36 deterministic creative proposal and approval transactions.

The kernel is deliberately small: it wraps the existing M28 phrase candidate
engine and Score freeze/branch/restore operations. It never mutates an active
project; callers receive a detached Score and must explicitly persist/apply it.
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import asdict, dataclass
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
    """Immutable proposal tied to an exact Score revision and phrase lineage."""

    proposal_id: str
    phrase_id: str
    source_fingerprint: str
    candidate: PhraseCandidate
    policy: ProposalPolicy
    created_by: str = "reawarp-rule-provider"
    schema_version: int = PROPOSAL_SCHEMA_VERSION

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
        }


@dataclass(frozen=True, slots=True)
class ProposalDecision:
    proposal_id: str
    decision: str
    source_fingerprint: str
    decided_at: str
    rationale: str = ""

    def __post_init__(self) -> None:
        if self.decision not in {"approve", "reject"}:
            raise ValueError("decision must be approve or reject")
        for name in ("proposal_id", "source_fingerprint", "decided_at"):
            if not str(getattr(self, name)).strip():
                raise ValueError(f"{name} cannot be empty")
        object.__setattr__(self, "rationale", str(self.rationale).strip())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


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
        result, freeze_record = freeze_phrase_candidate(
            score, proposal.candidate, selection_note=decision.rationale,
        )
        record = {
            "schema_version": PROPOSAL_SCHEMA_VERSION,
            "proposal_id": proposal.proposal_id,
            "proposal": proposal.to_dict(),
            "decision": decision.to_dict(),
            "freeze": freeze_record,
        }
        metadata = copy.deepcopy(result.metadata)
        log = list(metadata.get("m36_experiment_log", []))
        log.append(record)
        metadata["m36_experiment_log"] = log
        result = Score.from_dict({**result.to_dict(), "metadata": metadata})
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
        metadata = copy.deepcopy(result.metadata)
        log = list(metadata.get("m36_experiment_log", []))
        log.append({
            "schema_version": PROPOSAL_SCHEMA_VERSION,
            "proposal_id": freeze.get("proposal_id", freeze.get("candidate_id")),
            "state": "restored",
            "phrase_id": phrase_id,
            "source_fingerprint": source_fingerprint,
            "result_fingerprint_before_log": score_fingerprint(result),
            "rationale": str(rationale).strip(),
        })
        metadata["m36_experiment_log"] = log
        result = Score.from_dict({**result.to_dict(), "metadata": metadata})
        return ProposalExecution(
            proposal_id=str(freeze.get("proposal_id", freeze.get("candidate_id"))),
            state="restored",
            source_fingerprint=source_fingerprint,
            result_fingerprint=score_fingerprint(result),
            result_score=result,
            provenance=log[-1],
        )
