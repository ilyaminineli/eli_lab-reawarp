"""Bridge M44's detached mutation results into existing M28/M23 candidate lifecycles.

These functions create ordinary, reviewable candidates. They never freeze a
phrase, promote a variation, or overwrite the source project automatically.
"""

from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

import numpy as np

from reawarp.composition.phrases import (
    MOTIF_DIMENSIONS,
    MotifTransformation,
    PhraseCandidate,
    PhraseCandidateBatch,
    PhrasePlan,
    _context_ids,
    _fingerprint,
    _phrase_for_score,
    _score_fingerprint,
)
from reawarp.composition.rhythm_evolution import RhythmMutationCandidate
from reawarp.core.project import ReawarpProject
from reawarp.transforms.break_evolution import (
    BreakEvolutionCandidate,
    audio_fingerprint,
)
from reawarp.variations import (
    VariationBatch,
    VariationCandidate,
    VariationCandidateRecord,
    VariationRequest,
    _attach_candidate,
    _candidate_seed,
    _signal_summary,
    clone_project,
    project_fingerprint,
)


def rhythm_candidate_to_phrase_batch(
    source_score: Any,
    candidate: RhythmMutationCandidate,
) -> PhraseCandidateBatch:
    """Wrap one accepted M44 Score candidate as a normal M28 phrase candidate."""
    if not isinstance(candidate, RhythmMutationCandidate):
        raise TypeError("candidate must be a RhythmMutationCandidate")
    if _score_fingerprint(source_score) != candidate.source_fingerprint:
        raise ValueError("M44 rhythm candidate source fingerprint is stale")
    if _score_fingerprint(candidate.output_score) != candidate.candidate_fingerprint:
        raise ValueError("M44 rhythm candidate output fingerprint is stale")

    source_plan = PhrasePlan.from_score(source_score)
    target_plan = PhrasePlan.from_score(candidate.output_score)
    source_phrase = _phrase_for_score(source_score, candidate.phrase_id)
    target_phrase = next(
        (item for item in target_plan.phrases if item.phrase_id == candidate.phrase_id),
        None,
    )
    if target_phrase is None:
        raise ValueError("M44 rhythm candidate removed its target phrase")
    if (
        source_phrase.start_beats != target_phrase.start_beats
        or source_phrase.end_beats != target_phrase.end_beats
        or source_phrase.roles != target_phrase.roles
        or source_phrase.motif_ids != target_phrase.motif_ids
    ):
        raise ValueError(
            "M44 rhythm candidate changed protected phrase identity")

    source_events_by_id = {
        event.event_id: event for event in source_score.events}
    source_ids = tuple(source_phrase.event_ids)
    target_ids = tuple(target_phrase.event_ids)
    target_id_set = set(target_ids)
    output_ids = {event.event_id for event in candidate.output_score.events}
    if not target_id_set.issubset(output_ids):
        raise ValueError(
            "M44 rhythm candidate phrase references missing output events")
    outside_source = {
        event.event_id: event.to_dict()
        for event in source_score.events
        if event.event_id not in set(source_ids)
    }
    outside_output = {
        event.event_id: event.to_dict()
        for event in candidate.output_score.events
        if event.event_id not in target_id_set
    }
    if outside_source != outside_output:
        raise ValueError(
            "M44 rhythm candidate changed events outside the target phrase")

    seed_name = str(candidate.lineage.get("seed_stream") or (
        f"m44/{candidate.algorithm_id}/{candidate.phrase_id}/{candidate.seed}"
    ))
    batch_id = f"m44-{candidate.candidate_id}"
    motif_id = (
        source_phrase.motif_ids[0]
        if source_phrase.motif_ids
        else f"phrase:{source_phrase.phrase_id}"
    )
    if candidate.algorithm_id == "rhythmic_rupture_grammar":
        operation = "rhythmic_rupture"
        changed_dimensions = ("rhythm", "silence")
    elif candidate.algorithm_id == "polymetric_phase_weave":
        operation = "polymetric_phase_weave"
        changed_dimensions = ("rhythm",)
    else:
        # Other registered algorithms must declare their M28 bridge semantics
        # explicitly instead of being silently relabelled as generic rupture.
        raise ValueError(
            f"no M28 candidate mapping for M44 algorithm {candidate.algorithm_id!r}"
        )
    changed_set = set(changed_dimensions)
    preserved_dimensions = tuple(
        item for item in MOTIF_DIMENSIONS if item not in changed_set
    )
    transformation = MotifTransformation(
        transformation_id=f"m44-transform-{candidate.candidate_id}",
        motif_id=motif_id,
        source_version=1,
        target_version=2,
        operation=operation,
        changed_dimensions=changed_dimensions,
        preserved_dimensions=preserved_dimensions,
        amount={
            "algorithm_id": candidate.algorithm_id,
            "algorithm_version": candidate.algorithm_version,
            "recipe": dict(candidate.recipe),
            "diagnostics": dict(candidate.provider_diagnostics),
        },
        seed=candidate.seed,
        source_event_ids=source_ids,
        target_event_ids=target_ids,
        implementation="chemistry-m44",
        notes="M44 provider candidate; awaiting human M28 selection.",
    )
    parent_candidate_id = None
    freeze = source_score.metadata.get("m28_phrase_freezes", {}).get(
        candidate.phrase_id
    )
    if isinstance(freeze, dict):
        parent_candidate_id = freeze.get("candidate_id")
    source_event_records = [
        source_events_by_id[item].to_dict()
        for item in source_ids
        if item in source_events_by_id
    ]
    base_phrase_fingerprint = _fingerprint({
        "phrase": source_phrase.to_dict(),
        "events": source_event_records,
        "parent_candidate_id": parent_candidate_id,
    })
    phrase_candidate = PhraseCandidate(
        candidate_id=candidate.candidate_id,
        phrase_id=candidate.phrase_id,
        index=1,
        base_score_fingerprint=candidate.source_fingerprint,
        base_phrase_fingerprint=base_phrase_fingerprint,
        candidate_score=candidate.output_score,
        operation=operation,
        transformation=transformation,
        seed_name=seed_name,
        seed=candidate.seed,
        source_event_ids=source_ids,
        target_event_ids=target_ids,
        config_delta={
            "m44_algorithm_id": candidate.algorithm_id,
            "m44_algorithm_version": candidate.algorithm_version,
            "m44_candidate_id": candidate.candidate_id,
            "recipe": dict(candidate.recipe),
        },
        generator_version="reawarp-m44-chemistry-v1",
        context_event_ids=_context_ids(source_score, source_phrase),
    )
    return PhraseCandidateBatch(
        batch_id=batch_id,
        phrase_id=candidate.phrase_id,
        base_score_fingerprint=candidate.source_fingerprint,
        base_phrase_fingerprint=base_phrase_fingerprint,
        candidates=(phrase_candidate,),
    )


def break_candidate_to_variation_batch(
    base_project: ReawarpProject,
    stem_name: str,
    candidate: BreakEvolutionCandidate,
    *,
    region_start_frame: int = 0,
    label: str = "Chemistry break reassembly",
) -> VariationBatch:
    """Wrap a source-bound break render as a normal M23 stem variation.

    The selected region must still match the audio hash used by M44. The new
    project is detached, same-length and changes only the selected stem range.
    """
    if not isinstance(base_project, ReawarpProject):
        raise TypeError("base_project must be a ReawarpProject")
    if not isinstance(candidate, BreakEvolutionCandidate):
        raise TypeError("candidate must be a BreakEvolutionCandidate")
    stem = str(stem_name).strip()
    if not stem or stem not in base_project.stems:
        raise ValueError(f"unknown variation target stem: {stem!r}")
    if (
        isinstance(region_start_frame, bool)
        or not isinstance(region_start_frame, int)
        or region_start_frame < 0
    ):
        raise ValueError("region_start_frame must be a non-negative integer")
    if candidate.source_sample_rate != base_project.sample_rate:
        raise ValueError(
            "break candidate sample rate does not match the base project")

    source_stem = np.asarray(base_project.stems[stem], dtype=np.float32)
    region_end = region_start_frame + candidate.source_frame_count
    if region_end > len(source_stem):
        raise ValueError(
            "break candidate source region extends beyond the target stem")
    source_region = np.ascontiguousarray(
        source_stem[region_start_frame:region_end], dtype=np.float32
    )
    if audio_fingerprint(source_region, base_project.sample_rate) != candidate.source_sha256:
        raise ValueError(
            "break candidate source fingerprint no longer matches the project region")
    output_audio = np.asarray(candidate.audio, dtype=np.float32)
    if (
        len(output_audio) != candidate.source_frame_count
        or output_audio.shape != source_region.shape
    ):
        raise ValueError(
            "break variation output must preserve the selected source region frame/channel shape"
        )
    if audio_fingerprint(output_audio, base_project.sample_rate) != candidate.output_sha256:
        raise ValueError(
            "break candidate output fingerprint does not match its audio")

    frozen_fingerprint = project_fingerprint(base_project)
    project = clone_project(base_project)
    stems = dict(project.stems)
    updated_stem = np.asarray(stems[stem], dtype=np.float32).copy()
    updated_stem[region_start_frame:region_end] = output_audio
    stems[stem] = updated_stem
    project.stems = stems

    batch_material = {
        "base_project_fingerprint": frozen_fingerprint,
        "stem": stem,
        "region_start_frame": region_start_frame,
        "region_end_frame": region_end,
        "candidate_id": candidate.candidate_id,
        "output_sha256": candidate.output_sha256,
    }
    batch_id = hashlib.sha256(
        json.dumps(
            batch_material, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
    ).hexdigest()[:16]
    variation_seed = _candidate_seed(project.config.seed, batch_id, 1)
    candidate_id = hashlib.sha256(
        f"{batch_id}:1:{variation_seed}".encode("utf-8")
    ).hexdigest()[:20]
    parent_record = base_project.metadata.get("m23_candidate", {})
    parent_candidate_id = (
        parent_record.get("candidate_id")
        if isinstance(parent_record, dict) else None
    )
    request = VariationRequest(
        mode="stems",
        targets=(stem,),
        count=1,
        label=label,
    )
    chemistry_record = {
        "candidate_id": candidate.candidate_id,
        "algorithm_id": candidate.algorithm_id,
        "algorithm_version": candidate.algorithm_version,
        "seed": candidate.seed,
        "source_sha256": candidate.source_sha256,
        "output_sha256": candidate.output_sha256,
        "recipe": dict(candidate.recipe),
        "placements": [item.to_dict() for item in candidate.placements],
        "diagnostics": dict(candidate.diagnostics),
    }
    record = VariationCandidateRecord(
        candidate_id=candidate_id,
        batch_id=batch_id,
        index=1,
        label=label,
        mode="stems",
        targets=(stem,),
        base_project_fingerprint=frozen_fingerprint,
        parent_candidate_id=parent_candidate_id,
        root_seed=base_project.config.seed,
        variation_seed=variation_seed,
        seed_lineage={
            "root_seed": base_project.config.seed,
            "variation_seed": variation_seed,
            "m44_candidate_id": candidate.candidate_id,
            "source_sha256": candidate.source_sha256,
            "output_sha256": candidate.output_sha256,
            "region_start_frame": region_start_frame,
            "region_end_frame": region_end,
            "chemistry_break_genealogy": chemistry_record,
        },
        changed_parameters={
            "targets": [stem],
            "chemistry": {
                "algorithm_id": candidate.algorithm_id,
                "algorithm_version": candidate.algorithm_version,
                "seed": candidate.seed,
                "source_sha256": candidate.source_sha256,
                "output_sha256": candidate.output_sha256,
                "recipe": dict(candidate.recipe),
                "placements": [item.to_dict() for item in candidate.placements],
                "diagnostics": dict(candidate.diagnostics),
            },
            "region": {
                "stem": stem,
                "start_frame": region_start_frame,
                "end_frame": region_end,
                "frame_count": candidate.source_frame_count,
            },
        },
        technical_metrics={
            stem: _signal_summary(output_audio, base_project.sample_rate)
        },
    )
    _attach_candidate(project, record)
    return VariationBatch(
        batch_id=batch_id,
        base_project_fingerprint=frozen_fingerprint,
        request=request,
        candidates=[VariationCandidate(record, project)],
    )
