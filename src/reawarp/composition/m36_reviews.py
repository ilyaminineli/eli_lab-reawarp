"""M36-A3 project-scoped proposal review persistence.

Review history belongs to ReawarpProject metadata, not Score metadata. It can
therefore survive project.json export/reopen without changing musical Score
fingerprints or making unrelated phrase candidates stale.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping, TYPE_CHECKING

from reawarp.composition.m36_proposals import (
    CreativeProposal,
    CreativeProposalService,
    DecisionRecord,
    ProposalExecution,
)

if TYPE_CHECKING:
    from reawarp.core.project import ReawarpProject

M36_REVIEW_SCHEMA_VERSION = 1
M36_REVIEW_METADATA_KEY = "m36_review_log"
M36_REVIEW_EXPORT_FORMAT = "eli_lab_reawarp_m36_review_export"


def _json_copy(value: Any, field_name: str) -> Any:
    try:
        return json.loads(
            json.dumps(
                value,
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            )
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"{field_name} must be finite JSON-compatible data"
        ) from exc


def _digest(value: Any) -> str:
    encoded = json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class M36ReviewStore:
    """Explicit project-scoped storage for accepted and rejected M36 reviews.

    The store never edits the active Score. Callers decide when to save/export
    the owning project. Deletion removes only the selected review record.
    """

    def _state(self, project: ReawarpProject) -> dict[str, Any]:
        metadata = getattr(project, "metadata", None)
        if not isinstance(metadata, dict):
            raise ValueError("Reawarp project metadata must be an object")
        state = metadata.get(M36_REVIEW_METADATA_KEY)
        if state is None:
            return {"schema_version": M36_REVIEW_SCHEMA_VERSION, "records": []}
        if not isinstance(state, dict):
            raise ValueError("M36 review log must be an object")
        if state.get("schema_version") != M36_REVIEW_SCHEMA_VERSION:
            raise ValueError("unsupported M36 review log schema")
        records = state.get("records")
        if not isinstance(records, list) or any(
            not isinstance(item, dict) for item in records
        ):
            raise ValueError("M36 review records must be a list of objects")
        review_ids = [item.get("review_id") for item in records]
        if any(not isinstance(item, str) or not item for item in review_ids):
            raise ValueError("M36 review records require non-empty review IDs")
        if len(review_ids) != len(set(review_ids)):
            raise ValueError("M36 review IDs must be unique")
        return _json_copy(state, "M36 review log")

    def list_reviews(self, project: ReawarpProject) -> tuple[dict[str, Any], ...]:
        """Return detached review records in their original decision order."""
        state = self._state(project)
        return tuple(_json_copy(item, "M36 review record") for item in state["records"])

    def get_review(
        self, project: ReawarpProject, review_id: str
    ) -> dict[str, Any] | None:
        target = str(review_id).strip()
        if not target:
            raise ValueError("review_id cannot be empty")
        for record in self.list_reviews(project):
            if record["review_id"] == target:
                return record
        return None

    def record_decision(
        self,
        project: ReawarpProject,
        proposal: CreativeProposal,
        decision: DecisionRecord,
        *,
        context: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Persist a valid approve/reject decision in project metadata.

        A decision is stored separately from application. An approved proposal
        is not applied by this method; execution still requires the existing
        explicit CreativeProposalService.apply call.
        """
        if not isinstance(proposal, CreativeProposal):
            raise TypeError("proposal must be a CreativeProposal")
        if not isinstance(decision, DecisionRecord):
            raise TypeError("decision must be a DecisionRecord")
        if decision.proposal_id != proposal.proposal_id:
            raise ValueError("decision belongs to another proposal")

        score = project.to_score()
        validation = CreativeProposalService().validate(score, proposal)
        if not validation.valid:
            raise ValueError(
                "proposal cannot be recorded: " + "; ".join(validation.errors)
            )
        if decision.source_fingerprint != validation.source_fingerprint:
            raise ValueError("decision is stale for the current project Score")

        review_payload = {
            "proposal_id": proposal.proposal_id,
            "source_fingerprint": validation.source_fingerprint,
            "proposal_fingerprint": validation.proposal_fingerprint,
            "proposal": proposal.to_dict(include_score=False),
            "decision": decision.to_dict(),
            "context": _json_copy(dict(context or {}), "review context"),
        }
        review_id = "m36-review-" + _digest(review_payload)[:20]
        record = {
            "schema_version": M36_REVIEW_SCHEMA_VERSION,
            "review_id": review_id,
            "proposal_id": proposal.proposal_id,
            "status": "approved" if decision.decision == "approve" else "rejected",
            "recorded_at": decision.decided_at,
            "source_fingerprint": validation.source_fingerprint,
            "proposal_fingerprint": validation.proposal_fingerprint,
            "proposal": review_payload["proposal"],
            "decision": decision.to_dict(),
            "validation": validation.to_dict(),
            "context": review_payload["context"],
            "execution": None,
        }

        state = self._state(project)
        existing = next(
            (item for item in state["records"] if item["review_id"] == review_id),
            None,
        )
        if existing is not None:
            return _json_copy(existing, "M36 review record")

        updated_state = {
            "schema_version": M36_REVIEW_SCHEMA_VERSION,
            "records": [*state["records"], record],
        }
        project.metadata = {
            **project.metadata,
            M36_REVIEW_METADATA_KEY: updated_state,
        }
        return _json_copy(record, "M36 review record")

    def link_execution(
        self,
        project: ReawarpProject,
        review_id: str,
        execution: ProposalExecution,
    ) -> dict[str, Any]:
        """Attach execution provenance to the exact previously approved review."""
        target = str(review_id).strip()
        if not target:
            raise ValueError("review_id cannot be empty")
        if not isinstance(execution, ProposalExecution):
            raise TypeError("execution must be a ProposalExecution")

        state = self._state(project)
        records = list(state["records"])
        index = next(
            (i for i, item in enumerate(records) if item["review_id"] == target),
            None,
        )
        if index is None:
            raise ValueError(f"unknown M36 review ID: {target}")
        record = dict(records[index])
        if record["status"] != "approved":
            raise ValueError("only an approved review can receive an execution")
        if record["proposal_id"] != execution.proposal_id:
            raise ValueError("execution belongs to a different proposal")
        if execution.state == "applied":
            if record["source_fingerprint"] != execution.source_fingerprint:
                raise ValueError("execution source does not match the approved review")
        else:
            prior_execution = record.get("execution")
            expected_phrase_id = record.get("proposal", {}).get("phrase_id")
            restored_phrase_id = execution.provenance.get("phrase_id")
            if (
                not isinstance(prior_execution, dict)
                or prior_execution.get("state") != "applied"
            ):
                raise ValueError(
                    "restoration requires a previously applied proposal"
                )
            if (
                not expected_phrase_id
                or restored_phrase_id != expected_phrase_id
            ):
                raise ValueError(
                    "restoration phrase does not match the approved proposal"
                )
            # The exact M28 freeze record and proposal ID are the structural
            # guard. The source fingerprint is retained below for audit but
            # may differ from the pre-render applied Score after renderer-only
            # metadata (timings, render report) has been attached.
        execution_provenance = dict(execution.provenance)
        # Proposal and decision payloads already live in the enclosing review
        # record. Store only execution-specific structural lineage here.
        execution_entry = {
            "state": execution.state,
            "source_fingerprint": execution.source_fingerprint,
            "result_fingerprint": execution.result_fingerprint,
            "freeze": _json_copy(
                execution_provenance.get("freeze", {}),
                "execution freeze provenance",
            ),
            "restoration": (
                _json_copy(execution_provenance, "restoration provenance")
                if execution.state == "restored"
                else None
            ),
        }
        history = list(record.get("execution_history", []))
        entry_fingerprint = _digest(execution_entry)
        if not any(
            item.get("entry_fingerprint") == entry_fingerprint
            for item in history
        ):
            history.append({
                **execution_entry,
                "entry_fingerprint": entry_fingerprint,
            })
        record["execution"] = execution_entry
        record["execution_history"] = history
        records[index] = record
        project.metadata = {
            **project.metadata,
            M36_REVIEW_METADATA_KEY: {
                "schema_version": M36_REVIEW_SCHEMA_VERSION,
                "records": records,
            },
        }
        return _json_copy(record, "M36 review record")

    def delete_review(self, project: ReawarpProject, review_id: str) -> bool:
        """Delete one explicitly selected review record from project metadata."""
        target = str(review_id).strip()
        if not target:
            raise ValueError("review_id cannot be empty")
        state = self._state(project)
        records = [item for item in state["records"] if item["review_id"] != target]
        if len(records) == len(state["records"]):
            return False
        project.metadata = {
            **project.metadata,
            M36_REVIEW_METADATA_KEY: {
                "schema_version": M36_REVIEW_SCHEMA_VERSION,
                "records": records,
            },
        }
        return True

    def export_reviews(self, project: ReawarpProject) -> dict[str, Any]:
        """Return a portable JSON document; no audio binaries or global profile."""
        return {
            "format": M36_REVIEW_EXPORT_FORMAT,
            "schema_version": M36_REVIEW_SCHEMA_VERSION,
            "records": list(self.list_reviews(project)),
        }
