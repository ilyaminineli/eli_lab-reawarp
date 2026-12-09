"""Chemistry research adapters for the production M44 mutation contracts.

The chemistry branch owns the musical algorithms and source-fragment genealogy.
M44 owns candidate validation, source isolation and project/phrase lifecycle.
This module is deliberately duck-typed so chemistry research tests do not need
to import the strategy branch's production services before the PR is integrated.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from collections.abc import Mapping
from typing import Any

import numpy as np

from reawarp.composition.chemistry_rhythm_providers import (
    PolymetricPhaseWeaveProvider,
    _cancel as _cancel_rhythm,
    _scope as _rhythm_scope,
    _validated_score as _validated_rhythm_score,
)
from reawarp.composition import break_genealogy as _break_genealogy
from reawarp.composition import rupture_research as _rupture_research

try:  # Available after chemistry is integrated into the M44 production branch.
    from reawarp.transforms.break_evolution import (
        BreakEvolutionOutput,
        BreakFragmentPlacement,
    )
except ImportError:  # Keep chemistry's standalone research test workflow runnable.
    from dataclasses import dataclass, field

    @dataclass(frozen=True, slots=True)
    class BreakFragmentPlacement:  # type: ignore[no-redef]
        fragment_id: str
        source_start_frame: int
        source_end_frame: int
        output_start_frame: int
        output_end_frame: int
        transform: str = "forward"
        placement_id: str = ""
        ancestry: tuple[str, ...] = ()

        def to_dict(self) -> dict[str, Any]:
            return {
                "placement_id": self.placement_id,
                "fragment_id": self.fragment_id,
                "source_start_frame": self.source_start_frame,
                "source_end_frame": self.source_end_frame,
                "output_start_frame": self.output_start_frame,
                "output_end_frame": self.output_end_frame,
                "transform": self.transform,
                "ancestry": list(self.ancestry),
            }

    @dataclass(frozen=True, slots=True)
    class BreakEvolutionOutput:  # type: ignore[no-redef]
        audio: np.ndarray
        placements: tuple[BreakFragmentPlacement, ...]
        diagnostics: Mapping[str, Any] = field(default_factory=dict)


def _cancel(event: Any | None, stage: str) -> None:
    if event is not None and event.is_set():
        raise RuntimeError(f"chemistry M44 adapter cancelled during {stage}")


def _parameters(value: Any, label: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} must be a mapping")
    try:
        import json

        return json.loads(
            json.dumps(
                dict(value),
                sort_keys=True,
                ensure_ascii=False,
                allow_nan=False,
            )
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must contain finite JSON data") from exc


class ChemistryRuptureProvider:
    """Adapt CHEM-03's rupture grammar to M44's detached Score provider API."""

    algorithm_id = _rupture_research.RUPTURE_ALGORITHM_ID
    algorithm_version = str(_rupture_research.RUPTURE_ALGORITHM_VERSION)

    def __init__(self, research_api: Any | None = None) -> None:
        self.research_api = research_api or _rupture_research

    def validate_research_api(self) -> None:
        api = self.research_api
        if (
            getattr(api, "RUPTURE_ALGORITHM_ID", None)
            != _rupture_research.RUPTURE_ALGORITHM_ID
            or str(getattr(api, "RUPTURE_ALGORITHM_VERSION", ""))
            != str(_rupture_research.RUPTURE_ALGORITHM_VERSION)
            or not callable(getattr(api, "compose_rhythmic_rupture", None))
        ):
            raise RuntimeError(
                "chemistry rupture research API is missing or incompatible "
                "with rhythmic_rupture_grammar@1"
            )

    def mutate(
        self,
        score: Any,
        spec: Any,
        cancel_event: Any | None = None,
    ) -> Any:
        self.validate_research_api()
        _cancel_rhythm(cancel_event, "start")
        phrase, selected, in_scope = _rhythm_scope(score, spec)
        params = _parameters(spec.parameters, "rupture parameters")
        # Protected anchors remain in the algorithm's context window but are
        # excluded from the mutable set enforced by the M44 validator.
        source_events = tuple(
            event for event in score.events if event.event_id in in_scope
        )
        max_generated = int(
            params.get("max_generated_events", min(
                32, int(spec.max_event_count)))
        )
        if max_generated < 0:
            raise ValueError("max_generated_events must be non-negative")
        result = self.research_api.compose_rhythmic_rupture(
            source_events,
            phrase.start_beats,
            phrase.end_beats,
            profile=str(params.get("profile", "")),
            seed=spec.seed,
            protected_event_ids=tuple(spec.protected_event_ids),
            max_generated_events=min(
                max_generated, 128, int(spec.max_event_count)),
        )
        _cancel_rhythm(cancel_event, "rupture generation")
        roles = set(spec.target_roles)
        retained = tuple(
            event for event in score.events if event.event_id not in in_scope
        )
        output = _validated_rhythm_score(
            score,
            retained + tuple(result.events),
            phrase,
            selected,
            roles,
            int(spec.max_event_count),
        )
        metadata = copy.deepcopy(output.metadata)
        metadata["_m44_chemistry_result"] = {
            "schema_version": 1,
            "algorithm_id": self.algorithm_id,
            "algorithm_version": self.algorithm_version,
            "recipe": result.recipe.to_dict(),
            "diagnostics": {
                "preserved_event_ids": list(
                    getattr(result, "preserved_event_ids", ())
                ),
                "omitted_event_ids": list(
                    getattr(result, "omitted_event_ids", ())
                ),
                "derived_event_ids": list(
                    getattr(result, "derived_event_ids", ())
                ),
            },
        }
        return replace(output, metadata=metadata)


class ChemistryBreakGenealogyProvider:
    """Adapt CHEM-03 source genealogy to M44's immutable audio-break provider."""

    algorithm_id = _break_genealogy.BREAK_GENEALOGY_ALGORITHM_ID
    algorithm_version = str(_break_genealogy.BREAK_GENEALOGY_ALGORITHM_VERSION)

    def __init__(self, research_api: Any | None = None) -> None:
        self.research_api = research_api or _break_genealogy

    def validate_research_api(self) -> None:
        api = self.research_api
        expected = (
            ("BREAK_GENEALOGY_ALGORITHM_ID",
             _break_genealogy.BREAK_GENEALOGY_ALGORITHM_ID),
            ("BREAK_GENEALOGY_ALGORITHM_VERSION",
             _break_genealogy.BREAK_GENEALOGY_ALGORITHM_VERSION),
        )
        compatible = all(
            getattr(api, name, None) == value for name, value in expected
        ) and all(
            callable(getattr(api, name, None))
            for name in (
                "analyze_break_genealogy",
                "plan_fragment_reassembly",
                "apply_fragment_reassembly",
            )
        )
        if not compatible:
            raise RuntimeError(
                "chemistry break-genealogy research API is missing or incompatible "
                "with break_fragment_genealogy@1"
            )

    def reassemble(
        self,
        source_audio: np.ndarray,
        sample_rate: int,
        spec: Any,
        cancel_event: Any | None = None,
    ) -> BreakEvolutionOutput:
        self.validate_research_api()
        _cancel(cancel_event, "break analysis")
        if isinstance(sample_rate, bool) or not isinstance(sample_rate, int) or sample_rate <= 0:
            raise ValueError(
                "break genealogy sample_rate must be a positive integer")
        samples = np.asarray(source_audio, dtype=np.float32)
        if samples.ndim not in (1, 2) or samples.shape[0] < 1:
            raise ValueError(
                "break genealogy source must be non-empty mono or stereo audio")
        if samples.ndim == 2 and samples.shape[1] not in (1, 2):
            raise ValueError(
                "break genealogy source must be mono or stereo audio")
        if not np.isfinite(samples).all():
            raise ValueError(
                "break genealogy source must contain finite samples")

        recipe_request = _parameters(spec.recipe, "break genealogy recipe")
        threshold = float(recipe_request.get("threshold", 0.18))
        min_interval_ms = float(recipe_request.get("min_interval_ms", 28.0))
        max_fragments = int(recipe_request.get("max_fragments", 64))
        genealogy = self.research_api.analyze_break_genealogy(
            samples.copy(),
            sample_rate,
            threshold=threshold,
            min_interval_ms=min_interval_ms,
            max_fragments=max_fragments,
        )
        _cancel(cancel_event, "genealogy analysis")

        windows = tuple((int(start), int(end))
                        for start, end in spec.source_windows)
        if any(end > len(samples) for _start, end in windows):
            raise ValueError(
                "break genealogy source window exceeds the input audio")
        eligible = tuple(
            fragment.fragment_id
            for fragment in genealogy.leaf_fragments
            if any(
                fragment.source_start_frame >= start
                and fragment.source_end_frame <= end
                for start, end in windows
            )
        )
        requested_fragments = recipe_request.get("fragment_ids")
        if requested_fragments is not None:
            requested = tuple(str(item) for item in requested_fragments)
            if not requested:
                raise ValueError("fragment_ids cannot be empty")
            missing = set(requested) - set(eligible)
            if missing:
                raise ValueError(
                    "requested break fragments fall outside allowed source windows "
                    "or are not current leaves: " + ", ".join(sorted(missing))
                )
            fragment_ids = requested
        else:
            fragment_ids = eligible

        mode = str(recipe_request.get("mode", "cutup"))
        output_frames = int(recipe_request.get("output_frames", len(samples)))
        if output_frames > int(spec.max_output_frames):
            raise ValueError(
                "break genealogy output_frames exceeds the M44 output frame budget"
            )
        if output_frames < 1:
            raise ValueError("break genealogy output_frames must be positive")
        max_placements = min(
            int(recipe_request.get("max_placements", 128)),
            int(_break_genealogy.MAX_REASSEMBLY_PLACEMENTS),
        )
        _cancel(cancel_event, "recipe planning")
        recipe = self.research_api.plan_fragment_reassembly(
            genealogy,
            mode=mode,
            seed=spec.seed,
            fragment_ids=fragment_ids,
            output_frames=output_frames,
            max_placements=max_placements,
            stutter_repeats=int(recipe_request.get("stutter_repeats", 4)),
            gap_ms=float(recipe_request.get("gap_ms", 18.0)),
            crossfade_ms=float(recipe_request.get("crossfade_ms", 0.0)),
            crossfade_curve=str(recipe_request.get(
                "crossfade_curve", "equal_power")),
        )
        _cancel(cancel_event, "recipe planning")
        edge_fade_ms = float(recipe_request.get("edge_fade_ms", 1.5))
        rendered = self.research_api.apply_fragment_reassembly(
            genealogy,
            recipe,
            edge_fade_ms=edge_fade_ms,
        )
        _cancel(cancel_event, "break rendering")

        audio = np.ascontiguousarray(rendered.audio, dtype=np.float32).copy()
        if audio.ndim not in (1, 2) or not np.isfinite(audio).all():
            raise ValueError(
                "chemistry break reassembly returned invalid audio")
        if audio.ndim == 2 and audio.shape[1] != (1 if samples.ndim == 1 else samples.shape[1]):
            raise ValueError(
                "chemistry break reassembly changed the source channel count")
        if len(audio) > int(spec.max_output_frames):
            raise ValueError(
                "chemistry break reassembly exceeded the M44 output frame budget")
        if len(audio) != int(recipe.output_frames):
            raise ValueError(
                "chemistry break reassembly frame count differs from its recipe")

        placements = tuple(
            BreakFragmentPlacement(
                fragment_id=str(item.fragment_id),
                source_start_frame=int(item.source_start_frame),
                source_end_frame=int(item.source_end_frame),
                output_start_frame=int(item.output_start_frame),
                output_end_frame=int(item.output_end_frame),
                transform=(
                    f"{getattr(item, 'gesture', 'source')}:"
                    f"{'reverse' if getattr(item, 'reverse', False) else 'forward'}"
                ),
                placement_id=(
                    f"placement-{int(getattr(item, 'placement_index', index)):04d}"
                ),
                ancestry=tuple(
                    str(value)
                    for value in getattr(item, "ancestry", (item.fragment_id,))
                ),
            )
            for index, item in enumerate(rendered.lineage)
        )
        if not placements:
            raise ValueError(
                "chemistry break reassembly returned no fragment lineage")

        return BreakEvolutionOutput(
            audio=audio,
            placements=placements,
            diagnostics={
                "genealogy": genealogy.manifest(),
                "research_recipe": recipe.to_dict(),
                "research_lineage": [
                    (
                        item.to_dict()
                        if callable(getattr(item, "to_dict", None))
                        else {
                            "placement_index": int(
                                getattr(item, "placement_index", index)
                            ),
                            "fragment_id": str(item.fragment_id),
                            "ancestry": [
                                str(value)
                                for value in getattr(
                                    item, "ancestry", (item.fragment_id,)
                                )
                            ],
                            "source_start_frame": int(item.source_start_frame),
                            "source_end_frame": int(item.source_end_frame),
                            "output_start_frame": int(item.output_start_frame),
                            "output_end_frame": int(item.output_end_frame),
                            "gesture": str(getattr(item, "gesture", "source")),
                            "reverse": bool(getattr(item, "reverse", False)),
                        }
                    )
                    for index, item in enumerate(rendered.lineage)
                ],
                "rationale": str(getattr(recipe, "rationale", "")),
                "edge_fade_ms": edge_fade_ms,
                "source_windows": [list(item) for item in windows],
            },
        )


def register_chemistry_m44_providers(
    rhythm_registry: Any,
    break_registry: Any,
    *,
    rupture_api: Any | None = None,
    break_api: Any | None = None,
) -> dict[str, Any]:
    """Register the accepted CHEM-02/03 providers in the real M44 registries."""
    rhythm_registry.register(PolymetricPhaseWeaveProvider())
    rhythm_registry.register(ChemistryRuptureProvider(rupture_api))
    break_registry.register(ChemistryBreakGenealogyProvider(break_api))
    return {
        "rhythm_registered": True,
        "break_registered": True,
        "rhythm_algorithms": (
            PolymetricPhaseWeaveProvider.algorithm_id + "@"
            + PolymetricPhaseWeaveProvider.algorithm_version,
            ChemistryRuptureProvider.algorithm_id + "@"
            + ChemistryRuptureProvider.algorithm_version,
        ),
        "break_algorithm": (
            ChemistryBreakGenealogyProvider.algorithm_id + "@"
            + ChemistryBreakGenealogyProvider.algorithm_version
        ),
    }
