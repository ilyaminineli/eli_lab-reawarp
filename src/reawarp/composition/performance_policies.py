"""Deterministic, state-aware musical policies for autonomous M45 sessions."""

from __future__ import annotations

from fractions import Fraction
from typing import Any, Mapping

from reawarp.composition.performance import PERFORMANCE_PROFILES
from reawarp.composition.performance_providers import (
    PerformanceActionProposal,
    PerformancePolicyRegistry,
    PerformanceSnapshot,
)
from reawarp.composition.section_memory import SectionMemory
from reawarp.core.random_streams import derive_seed

_PROFILE_RULES: dict[str, dict[str, Any]] = {
    "CHAOTIC": {
        "operations": ("inversion", "retrograde", "fragmentation", "displacement"),
        "weights": {"identity_retention": .08, "novelty": .36, "rhythmic_variety": .32, "density_fit": .09, "anchor_continuity": .15},
        "reason": "Break the established phrase grammar while retaining a traceable source identity.",
    },
    "ORGANIC": {
        "operations": ("transposition", "augmentation", "extension", "displacement"),
        "weights": {"identity_retention": .32, "novelty": .16, "rhythmic_variety": .18, "density_fit": .14, "anchor_continuity": .20},
        "reason": "Grow the phrase from its existing motif and keep its recognisable contour.",
    },
    "FRACTURED": {
        "operations": ("fragmentation", "truncation", "displacement"),
        "weights": {"identity_retention": .12, "novelty": .30, "rhythmic_variety": .28, "density_fit": .08, "anchor_continuity": .22},
        "reason": "Interrupt the phrase and expose discontinuous fragments without losing its boundary anchors.",
    },
    "HYPERACTIVE": {
        "operations": ("diminution", "extension", "displacement", "transposition"),
        "weights": {"identity_retention": .12, "novelty": .22, "rhythmic_variety": .32, "density_fit": .22, "anchor_continuity": .12},
        "reason": "Increase event motion and rhythmic pressure while retaining a phrase-level thread.",
    },
    "HYPNOTIC": {
        "operations": ("augmentation", "diminution", "displacement", "no_change"),
        "weights": {"identity_retention": .34, "novelty": .10, "rhythmic_variety": .18, "density_fit": .10, "anchor_continuity": .28},
        "reason": "Revisit a motif with gradual phase and duration changes rather than constant novelty.",
    },
    "ASYMMETRIC": {
        "operations": ("displacement", "retrograde", "augmentation", "diminution"),
        "weights": {"identity_retention": .14, "novelty": .22, "rhythmic_variety": .36, "density_fit": .12, "anchor_continuity": .16},
        "reason": "Rebalance the phrase's internal accents and temporal proportions.",
    },
    "AMBIENT": {
        "operations": ("augmentation", "fragmentation", "truncation", "no_change"),
        "weights": {"identity_retention": .28, "novelty": .16, "rhythmic_variety": .12, "density_fit": .08, "anchor_continuity": .36},
        "reason": "Open temporal space and let phrase material decay without forcing activity.",
    },
    "HYBRID": {
        "operations": ("inversion", "augmentation", "fragmentation", "displacement", "transposition"),
        "weights": {"identity_retention": .20, "novelty": .20, "rhythmic_variety": .20, "density_fit": .20, "anchor_continuity": .20},
        "reason": "Balance continuity, contrast and rhythmic invention across the phrase.",
    },
}


class BuiltinPerformancePolicy:
    """Pure proposal function: no project mutation, rendering or global RNG."""

    provider_version = "1"

    def __init__(self, profile_id: str) -> None:
        profile = str(profile_id).strip().upper()
        if profile not in _PROFILE_RULES:
            raise ValueError(
                f"unsupported built-in performance profile: {profile}")
        self.profile_id = profile
        self.provider_id = f"reawarp-{profile.casefold()}-policy"

    def propose_action(
        self,
        brief: Any,
        state: Any,
        snapshot: PerformanceSnapshot,
    ) -> PerformanceActionProposal | None:
        summaries = snapshot.diagnostics.get("phrase_summaries", ())
        candidates = []
        frozen = set(brief.frozen_phrase_ids) | set(state.frozen_phrase_ids)
        for item in summaries:
            if not isinstance(item, Mapping):
                continue
            phrase_id = str(item.get("phrase_id", "")).strip()
            if not phrase_id or phrase_id in frozen or phrase_id not in snapshot.phrase_ids:
                continue
            try:
                start = Fraction(str(item.get("start_beats", "0")))
                end = Fraction(str(item.get("end_beats", "0")))
                event_count = int(item.get("event_count", 0))
            except (TypeError, ValueError, ZeroDivisionError):
                continue
            if end <= start or event_count < 0:
                continue
            if end <= state.position_beats:
                continue
            candidates.append((start, end, phrase_id, item, event_count))
        if not candidates:
            return None
        candidates.sort(key=lambda item: (item[0], item[1], item[2]))
        eligible = [item for item in candidates if item[0]
                    <= state.position_beats < item[1]]
        chosen = eligible[0] if eligible else candidates[0]
        start, end, phrase_id, summary, event_count = chosen

        operations = list(_PROFILE_RULES[self.profile_id]["operations"])
        if event_count == 0:
            operations = ["no_change"]

        memory = None
        if isinstance(snapshot.section_memory, Mapping):
            try:
                memory = SectionMemory.from_dict(snapshot.section_memory)
            except (TypeError, ValueError, KeyError):
                memory = None
        motif_ids = set(str(item) for item in summary.get("motif_ids", ()))
        return_opportunities = (
            set(item.motif_id for item in memory.return_opportunities)
            if memory is not None else set()
        )
        if (
            self.profile_id in {"ORGANIC", "HYPNOTIC", "HYBRID"}
            and motif_ids & return_opportunities
            and event_count > 0
        ):
            # A memory invitation is a compositional constraint, not a random preset.
            operations = [item for item in operations if item in {
                "transposition", "augmentation", "displacement", "no_change"
            }] or ["no_change"]

        policy_seed_stream = (
            f"performance/policy/{self.profile_id}/phrase/{phrase_id}/"
            f"step/{state.decision_index + 1}"
        )
        seed = derive_seed(brief.seed, policy_seed_stream)
        mutation = float(brief.mutation)
        candidate_count = max(2, min(8, 2 + int(round(6.0 * mutation))))
        if self.profile_id == "HYPNOTIC":
            candidate_count = min(candidate_count, 4)
        if self.profile_id == "AMBIENT":
            candidate_count = min(candidate_count, 3)
        # Candidate order rotates deterministically per phrase/decision, but the
        # evaluator sees the full bounded family, not one randomly chosen action.
        offset = seed % len(operations)
        operations = operations[offset:] + operations[:offset]
        weights = dict(_PROFILE_RULES[self.profile_id]["weights"])
        chaos = float(brief.chaos)
        density_bias = float(brief.density)
        space_bias = float(brief.space)
        # CHAOS increases willingness to trade motif stability for rhythmic
        # invention; DENSITY and SPACE shape the corresponding counterweights.
        weights["novelty"] *= 0.70 + chaos * 0.65
        weights["rhythmic_variety"] *= 0.75 + chaos * 0.50
        weights["identity_retention"] *= 1.25 - chaos * 0.50
        weights["density_fit"] *= 0.75 + density_bias * 0.5
        weights["anchor_continuity"] *= 0.75 + space_bias * 0.5
        reason = _PROFILE_RULES[self.profile_id]["reason"]
        return PerformanceActionProposal(
            performance_id=brief.performance_id,
            base_revision=state.revision,
            target_kind="phrase",
            target_id=phrase_id,
            operation="develop_phrase",
            operation_version="1",
            reason=reason,
            source_fingerprint=snapshot.project_fingerprint,
            seed_stream=f"performance/{self.profile_id.casefold()}/{phrase_id}/"
                        f"develop/{state.decision_index + 1}",
            parameters={
                "candidate_count": candidate_count,
                "operations": operations,
                "quality_weights": weights,
                "target_density": density_bias,
                "profile": self.profile_id,
                "phrase_start_beats": str(start),
                "phrase_end_beats": str(end),
            },
            mutable_fields=("score.events", "m28_phrase_plan"),
            changed_dimensions=("phrase_development",),
            preserved_dimensions=("unrelated_phrases", "source_assets"),
            candidate_limit=candidate_count,
        )


def register_builtin_performance_policies(
    registry: PerformancePolicyRegistry,
) -> tuple[str, ...]:
    if not isinstance(registry, PerformancePolicyRegistry):
        raise TypeError("registry must be a PerformancePolicyRegistry")
    for profile in sorted(PERFORMANCE_PROFILES):
        registry.register(BuiltinPerformancePolicy(profile))
    return registry.available_profiles()


__all__ = ["BuiltinPerformancePolicy", "register_builtin_performance_policies"]
