"""Transparent, multi-objective musical evaluation for M45 phrase candidates."""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any, Mapping, Sequence

QUALITY_METRICS = (
    "identity_retention",
    "novelty",
    "rhythmic_variety",
    "density_fit",
    "anchor_continuity",
)


def _unit(value: Any, name: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a finite value in [0, 1]") from exc
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise ValueError(f"{name} must be a finite value in [0, 1]")
    return result


def _pitch(event: Any) -> float | None:
    value = getattr(event, "pitch", None)
    if value is None:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def _ordered(events: Sequence[Any]) -> tuple[Any, ...]:
    return tuple(sorted(
        events,
        key=lambda event: (
            getattr(event, "onset_beats", Fraction(0)),
            str(getattr(event, "voice_id", "")),
            str(getattr(event, "event_id", "")),
        ),
    ))


def evaluate_phrase_events(
    source_events: Sequence[Any],
    candidate_events: Sequence[Any],
    *,
    phrase_duration_beats: Fraction,
    target_density: float,
) -> dict[str, float]:
    """Return finite independent metrics; never collapse them into one score."""
    duration = phrase_duration_beats
    if not isinstance(duration, Fraction):
        duration = Fraction(str(duration))
    if duration <= 0:
        raise ValueError("phrase_duration_beats must be positive")
    density_target = _unit(target_density, "target_density")
    source = _ordered(tuple(source_events))
    candidate = _ordered(tuple(candidate_events))

    source_by_id = {str(item.event_id): item for item in source}
    candidate_by_id = {str(item.event_id): item for item in candidate}
    if len(source_by_id) != len(source) or len(candidate_by_id) != len(candidate):
        raise ValueError("phrase event IDs must be unique")

    if source:
        shared_ids = set(source_by_id) & set(candidate_by_id)
        pitch_similarities = []
        for event_id in shared_ids:
            left = _pitch(source_by_id[event_id])
            right = _pitch(candidate_by_id[event_id])
            if left is None or right is None:
                pitch_similarities.append(1.0 if left == right else 0.0)
            else:
                pitch_similarities.append(
                    max(0.0, 1.0 - abs(left - right) / 24.0))
        shared_pitch = (
            math.fsum(pitch_similarities) / len(pitch_similarities)
            if pitch_similarities else 0.0
        )
        identity_retention = (
            (len(shared_ids) / len(source)) * (0.65 + 0.35 * shared_pitch)
        )
    else:
        identity_retention = 1.0 if not candidate else 0.0

    source_ids = set(source_by_id)
    changed = len(source_ids ^ set(candidate_by_id))
    for event_id in source_ids & set(candidate_by_id):
        original, revised = source_by_id[event_id], candidate_by_id[event_id]
        if (
            original.onset_beats != revised.onset_beats
            or original.duration_beats != revised.duration_beats
            or original.pitch != revised.pitch
            or not math.isclose(
                float(original.velocity), float(revised.velocity),
                rel_tol=0.0, abs_tol=1e-9,
            )
        ):
            changed += 1
    novelty = (
        0.0 if not source and not candidate
        else min(1.0, changed / max(1, len(source) + len(candidate)))
    )

    onsets = [float(item.onset_beats) for item in candidate]
    intervals = [
        right - left for left, right in zip(onsets[:-1], onsets[1:])
        if right > left
    ]
    if len(intervals) < 2:
        rhythmic_variety = 0.0
    else:
        mean = math.fsum(intervals) / len(intervals)
        variance = math.fsum(
            (value - mean) ** 2 for value in intervals) / len(intervals)
        cv = math.sqrt(max(0.0, variance)) / max(mean, 1e-12)
        rhythmic_variety = cv / (1.0 + cv)

    events_per_grid = len(candidate) / max(1.0, float(duration) * 4.0)
    density_fit = max(
        0.0, 1.0 - abs(min(1.0, events_per_grid) - density_target))

    if not source and not candidate:
        anchor_continuity = 1.0
    elif not source or not candidate:
        anchor_continuity = 0.0
    else:
        source_first, source_last = source[0], source[-1]
        candidate_first, candidate_last = candidate[0], candidate[-1]
        anchor_scores = []
        for left, right in (
            (source_first, candidate_first),
            (source_last, candidate_last),
        ):
            time_delta = abs(
                float(left.onset_beats - source_first.onset_beats)
                - float(right.onset_beats - candidate_first.onset_beats)
            ) / max(1.0, float(duration))
            left_pitch, right_pitch = _pitch(left), _pitch(right)
            pitch_score = (
                1.0 if left_pitch == right_pitch
                else 0.0 if left_pitch is None or right_pitch is None
                else max(0.0, 1.0 - abs(left_pitch - right_pitch) / 24.0)
            )
            anchor_scores.append(
                0.55 * max(0.0, 1.0 - time_delta) + 0.45 * pitch_score
            )
        anchor_continuity = math.fsum(anchor_scores) / len(anchor_scores)

    return {
        "identity_retention": _unit(identity_retention, "identity_retention"),
        "novelty": _unit(novelty, "novelty"),
        "rhythmic_variety": _unit(rhythmic_variety, "rhythmic_variety"),
        "density_fit": _unit(density_fit, "density_fit"),
        "anchor_continuity": _unit(anchor_continuity, "anchor_continuity"),
    }


def _validated_metrics(value: Mapping[str, Any]) -> dict[str, float]:
    if set(value) != set(QUALITY_METRICS):
        raise ValueError(
            "candidate metrics must contain the complete quality vector")
    return {key: _unit(value[key], key) for key in QUALITY_METRICS}


def rank_phrase_candidates(
    evaluations: Mapping[str, Mapping[str, Any]],
    weights: Mapping[str, Any],
) -> tuple[str, ...]:
    """Rank non-dominated candidates first, then profile-weighted and by stable ID."""
    if not evaluations:
        raise ValueError(
            "at least one phrase candidate evaluation is required")
    if set(weights) != set(QUALITY_METRICS):
        raise ValueError(
            "quality weights must contain the complete quality vector")
    normalized_weights = {}
    for key in QUALITY_METRICS:
        try:
            amount = float(weights[key])
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(
                f"quality weight {key} must be finite and non-negative") from exc
        if not math.isfinite(amount) or amount < 0.0:
            raise ValueError(
                f"quality weight {key} must be finite and non-negative")
        normalized_weights[key] = amount
    total_weight = math.fsum(normalized_weights.values())
    if total_weight <= 0.0:
        raise ValueError("at least one quality weight must be positive")
    normalized_weights = {
        key: value / total_weight for key, value in normalized_weights.items()
    }
    metrics = {
        str(candidate_id): _validated_metrics(vector)
        for candidate_id, vector in evaluations.items()
    }
    if any(not candidate_id.strip() for candidate_id in metrics):
        raise ValueError("candidate IDs cannot be empty")

    def dominates(left: Mapping[str, float], right: Mapping[str, float]) -> bool:
        return (
            all(left[key] >= right[key] for key in QUALITY_METRICS)
            and any(left[key] > right[key] for key in QUALITY_METRICS)
        )

    frontier = {
        candidate_id
        for candidate_id, vector in metrics.items()
        if not any(
            other_id != candidate_id and dominates(other, vector)
            for other_id, other in metrics.items()
        )
    }

    def score(candidate_id: str) -> float:
        return math.fsum(
            metrics[candidate_id][key] * normalized_weights[key]
            for key in QUALITY_METRICS
        )

    return tuple(sorted(
        metrics,
        key=lambda candidate_id: (
            0 if candidate_id in frontier else 1,
            -score(candidate_id),
            candidate_id,
        ),
    ))


__all__ = ["QUALITY_METRICS",
           "evaluate_phrase_events", "rank_phrase_candidates"]
