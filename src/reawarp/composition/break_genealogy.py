"""Source-bound break fragmentation, lineage and audio reassembly research.

CHEM-03 extends symbolic rupture into imported audio material.  Fragments keep
their exact frame range in the immutable source break; recipes refer to those
fragments by stable ID and can be replayed against the same source fingerprint.
This is a research API, not a second production asset or candidate service.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from typing import Any, Sequence

import numpy as np

from reawarp.core.random_streams import derive_seed
from reawarp.transforms.analysis import auto_slice

BREAK_GENEALOGY_ALGORITHM_ID = "break_fragment_genealogy"
BREAK_GENEALOGY_ALGORITHM_VERSION = 1
REASSEMBLY_MODES = frozenset(
    {"cutup", "fracture", "stutter_return", "reverse_call"}
)
MAX_GENEALOGY_FRAGMENTS = 512
MAX_REASSEMBLY_PLACEMENTS = 256


def _audio_array(audio: np.ndarray) -> np.ndarray:
    samples = np.asarray(audio, dtype=np.float32)
    if samples.ndim == 1:
        pass
    elif samples.ndim == 2 and samples.shape[1] in (1, 2):
        pass
    else:
        raise ValueError(
            "audio must have shape (frames,), (frames, 1), or (frames, 2)"
        )
    if samples.shape[0] == 0:
        raise ValueError("source break cannot be empty")
    return np.ascontiguousarray(
        np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0),
        dtype=np.float32,
    )


def _mono(samples: np.ndarray) -> np.ndarray:
    if samples.ndim == 1:
        return samples
    return samples.mean(axis=1, dtype=np.float32)


def _source_fingerprint(samples: np.ndarray, sample_rate: int) -> str:
    header = json.dumps(
        {
            "sample_rate": int(sample_rate),
            "shape": list(samples.shape),
            "dtype": "float32",
            "algorithm": BREAK_GENEALOGY_ALGORITHM_ID,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    digest = hashlib.sha256()
    digest.update(header)
    digest.update(np.ascontiguousarray(samples, dtype="<f4").tobytes())
    return digest.hexdigest()


def _stable_id(namespace: str, *parts: object) -> str:
    payload = ":".join((namespace, *(str(item) for item in parts)))
    digest = hashlib.blake2s(payload.encode(
        "utf-8"), digest_size=10).hexdigest()
    return f"{namespace}-{digest}"


def _fragment_metrics(samples: np.ndarray) -> tuple[float, float, float, float]:
    mono = _mono(samples).astype(np.float64, copy=False)
    rms = float(np.sqrt(np.mean(mono * mono) + 1e-15))
    peak = float(np.max(np.abs(mono))) if mono.size else 0.0
    crest = peak / max(rms, 1e-12)
    zcr = (
        float(np.mean(np.signbit(mono[1:]) != np.signbit(mono[:-1])))
        if mono.size > 1
        else 0.0
    )
    return rms, peak, crest, zcr


@dataclass(frozen=True, slots=True)
class BreakFragment:
    """A source interval with stable identity and inspectable ancestry."""

    fragment_id: str
    parent_fragment_id: str
    source_start_frame: int
    source_end_frame: int
    depth: int
    split_method: str
    rms: float
    peak: float
    crest_factor: float
    zero_crossing_rate: float

    def __post_init__(self) -> None:
        if not self.fragment_id.strip() or not self.parent_fragment_id.strip():
            raise ValueError("fragment and parent IDs cannot be empty")
        if (
            isinstance(self.source_start_frame, bool)
            or isinstance(self.source_end_frame, bool)
            or self.source_start_frame < 0
            or self.source_end_frame <= self.source_start_frame
        ):
            raise ValueError(
                "fragment frame range must be a non-empty positive interval")
        if isinstance(self.depth, bool) or self.depth < 1:
            raise ValueError("fragment depth must be at least one")
        if not self.split_method.strip():
            raise ValueError("split_method cannot be empty")
        metrics = (self.rms, self.peak, self.crest_factor,
                   self.zero_crossing_rate)
        if any(not math.isfinite(float(value)) or value < 0 for value in metrics):
            raise ValueError(
                "fragment metrics must be finite and non-negative")

    @property
    def frame_count(self) -> int:
        return self.source_end_frame - self.source_start_frame

    def duration_ms(self, sample_rate: int) -> float:
        if sample_rate <= 0:
            raise ValueError("sample_rate must be positive")
        return 1000.0 * self.frame_count / sample_rate

    def to_dict(self) -> dict[str, Any]:
        return {
            "fragment_id": self.fragment_id,
            "parent_fragment_id": self.parent_fragment_id,
            "source_start_frame": self.source_start_frame,
            "source_end_frame": self.source_end_frame,
            "frame_count": self.frame_count,
            "depth": self.depth,
            "split_method": self.split_method,
            "rms": self.rms,
            "peak": self.peak,
            "crest_factor": self.crest_factor,
            "zero_crossing_rate": self.zero_crossing_rate,
        }


@dataclass(frozen=True, slots=True)
class BreakGenealogy:
    """A source break plus a tree of intervals that point back into that source."""

    source_id: str
    source_fingerprint: str
    sample_rate: int
    frame_count: int
    fragments: tuple[BreakFragment, ...]
    source_audio: np.ndarray = field(compare=False, repr=False)

    def __post_init__(self) -> None:
        if not self.source_id.strip() or not self.source_fingerprint.strip():
            raise ValueError("source identity and fingerprint cannot be empty")
        if isinstance(self.sample_rate, bool) or self.sample_rate <= 0:
            raise ValueError("sample_rate must be positive")
        if isinstance(self.frame_count, bool) or self.frame_count <= 0:
            raise ValueError("frame_count must be positive")
        samples = _audio_array(self.source_audio)
        if samples.shape[0] != self.frame_count:
            raise ValueError(
                "source_audio frame count does not match genealogy")
        if _source_fingerprint(samples, self.sample_rate) != self.source_fingerprint:
            raise ValueError("source_audio does not match its fingerprint")
        nodes = tuple(self.fragments)
        if len(nodes) > MAX_GENEALOGY_FRAGMENTS:
            raise ValueError(
                f"genealogy exceeds {MAX_GENEALOGY_FRAGMENTS} fragments"
            )
        ids = [node.fragment_id for node in nodes]
        if len(ids) != len(set(ids)):
            raise ValueError("fragment IDs must be unique")
        by_id = {node.fragment_id: node for node in nodes}
        for node in nodes:
            if node.source_end_frame > self.frame_count:
                raise ValueError("fragment extends beyond source audio")
            if node.parent_fragment_id == self.source_id:
                if node.depth != 1:
                    raise ValueError(
                        "direct source fragments must have depth one")
                continue
            parent = by_id.get(node.parent_fragment_id)
            if parent is None:
                raise ValueError("fragment parent is missing from genealogy")
            if node.depth != parent.depth + 1:
                raise ValueError("child fragment depth must follow its parent")
            if (
                node.source_start_frame < parent.source_start_frame
                or node.source_end_frame > parent.source_end_frame
            ):
                raise ValueError(
                    "child fragment must remain inside its parent region")
        samples = samples.copy()
        samples.setflags(write=False)
        object.__setattr__(self, "source_audio", samples)
        object.__setattr__(self, "fragments", nodes)

    @property
    def channels(self) -> int:
        return 1 if self.source_audio.ndim == 1 else int(self.source_audio.shape[1])

    @property
    def leaf_fragments(self) -> tuple[BreakFragment, ...]:
        parent_ids = {
            node.parent_fragment_id
            for node in self.fragments
            if node.parent_fragment_id != self.source_id
        }
        return tuple(
            sorted(
                (node for node in self.fragments if node.fragment_id not in parent_ids),
                key=lambda item: (
                    item.source_start_frame,
                    item.source_end_frame,
                    item.fragment_id,
                ),
            )
        )

    def fragment(self, fragment_id: str) -> BreakFragment:
        for node in self.fragments:
            if node.fragment_id == fragment_id:
                return node
        raise KeyError(f"unknown fragment ID: {fragment_id}")

    def ancestry(self, fragment_id: str) -> tuple[str, ...]:
        """Return fragment IDs from the selected node to the source identity."""
        node = self.fragment(fragment_id)
        lineage = [node.fragment_id]
        while node.parent_fragment_id != self.source_id:
            node = self.fragment(node.parent_fragment_id)
            lineage.append(node.fragment_id)
        lineage.append(self.source_id)
        return tuple(lineage)

    def manifest(self) -> dict[str, Any]:
        """Return JSON-safe source and lineage metadata (not the waveform)."""
        return {
            "format": "eli_lab_reawarp_break_genealogy",
            "algorithm_id": BREAK_GENEALOGY_ALGORITHM_ID,
            "algorithm_version": BREAK_GENEALOGY_ALGORITHM_VERSION,
            "source_id": self.source_id,
            "source_fingerprint": self.source_fingerprint,
            "sample_rate": self.sample_rate,
            "frame_count": self.frame_count,
            "channels": self.channels,
            "fragments": [node.to_dict() for node in self.fragments],
            "leaf_fragment_ids": [node.fragment_id for node in self.leaf_fragments],
        }


def _make_fragment(
    source_id: str,
    source_fingerprint: str,
    samples: np.ndarray,
    start: int,
    end: int,
    *,
    parent_fragment_id: str,
    depth: int,
    split_method: str,
) -> BreakFragment:
    rms, peak, crest, zcr = _fragment_metrics(samples[start:end])
    fragment_id = _stable_id(
        "fragment",
        source_fingerprint,
        parent_fragment_id,
        start,
        end,
        depth,
        split_method,
    )
    return BreakFragment(
        fragment_id=fragment_id,
        parent_fragment_id=parent_fragment_id,
        source_start_frame=int(start),
        source_end_frame=int(end),
        depth=int(depth),
        split_method=split_method,
        rms=rms,
        peak=peak,
        crest_factor=crest,
        zero_crossing_rate=zcr,
    )


def analyze_break_genealogy(
    audio: np.ndarray,
    sample_rate: int,
    *,
    threshold: float = 0.18,
    min_interval_ms: float = 28.0,
    max_fragments: int = 64,
) -> BreakGenealogy:
    """Detect transients and build source-bound fragments over the full break.

    Boundaries are measured in original audio frames.  The resulting fragments
    partition the break and retain exact source offsets; no resampling, slicing
    ambiguity or audio copy is introduced into the lineage metadata.
    """
    if isinstance(sample_rate, bool) or not isinstance(sample_rate, int) or sample_rate <= 0:
        raise ValueError("sample_rate must be a positive integer")
    if isinstance(max_fragments, bool) or not isinstance(max_fragments, int):
        raise ValueError("max_fragments must be an integer")
    if not 1 <= max_fragments <= MAX_GENEALOGY_FRAGMENTS:
        raise ValueError(
            f"max_fragments must be between 1 and {MAX_GENEALOGY_FRAGMENTS}"
        )
    if not math.isfinite(float(min_interval_ms)) or min_interval_ms < 0:
        raise ValueError("min_interval_ms must be finite and non-negative")
    samples = _audio_array(audio)
    fingerprint = _source_fingerprint(samples, sample_rate)
    source_id = f"break-{fingerprint[:20]}"
    slices = auto_slice(
        samples,
        sample_rate,
        threshold=threshold,
        min_interval_ms=min_interval_ms,
        max_slices=max_fragments,
    )
    nodes = tuple(
        _make_fragment(
            source_id,
            fingerprint,
            samples,
            item.start,
            item.end,
            parent_fragment_id=source_id,
            depth=1,
            split_method="transient",
        )
        for item in slices
    )
    return BreakGenealogy(
        source_id=source_id,
        source_fingerprint=fingerprint,
        sample_rate=sample_rate,
        frame_count=int(samples.shape[0]),
        fragments=nodes,
        source_audio=samples,
    )


def subdivide_fragment(
    genealogy: BreakGenealogy,
    fragment_id: str,
    boundaries: Sequence[int],
) -> BreakGenealogy:
    """Add child regions using absolute source-frame boundaries.

    The parent remains in the genealogy as provenance, while only its children
    become leaves eligible for default reassembly.  This permits recursive
    transient-to-microcut refinement without losing the original interval.
    """
    parent = genealogy.fragment(fragment_id)
    if fragment_id not in {node.fragment_id for node in genealogy.leaf_fragments}:
        raise ValueError("only a leaf fragment can be subdivided")
    points = tuple(boundaries)
    if not points:
        raise ValueError("at least one interior boundary is required")
    if any(isinstance(point, bool) or not isinstance(point, int) for point in points):
        raise ValueError("boundaries must be integer source-frame positions")
    if tuple(sorted(set(points))) != points:
        raise ValueError("boundaries must be unique and strictly increasing")
    if any(
        point <= parent.source_start_frame or point >= parent.source_end_frame
        for point in points
    ):
        raise ValueError(
            "boundaries must lie strictly inside the parent fragment")
    edges = (parent.source_start_frame, *points, parent.source_end_frame)
    children = tuple(
        _make_fragment(
            genealogy.source_id,
            genealogy.source_fingerprint,
            genealogy.source_audio,
            start,
            end,
            parent_fragment_id=parent.fragment_id,
            depth=parent.depth + 1,
            split_method="manual_subdivision",
        )
        for start, end in zip(edges[:-1], edges[1:])
    )
    if len(genealogy.fragments) + len(children) > MAX_GENEALOGY_FRAGMENTS:
        raise ValueError(
            f"genealogy exceeds {MAX_GENEALOGY_FRAGMENTS} fragments"
        )
    return BreakGenealogy(
        source_id=genealogy.source_id,
        source_fingerprint=genealogy.source_fingerprint,
        sample_rate=genealogy.sample_rate,
        frame_count=genealogy.frame_count,
        fragments=genealogy.fragments + children,
        source_audio=genealogy.source_audio,
    )


@dataclass(frozen=True, slots=True)
class FragmentPlacement:
    """One source fragment placed at an exact output-frame interval."""

    fragment_id: str
    start_frame: int
    duration_frames: int
    reverse: bool = False
    gain: float = 1.0
    gesture: str = "source"

    def __post_init__(self) -> None:
        if not self.fragment_id.strip():
            raise ValueError("placement fragment_id cannot be empty")
        if (
            isinstance(self.start_frame, bool)
            or isinstance(self.duration_frames, bool)
            or self.start_frame < 0
            or self.duration_frames <= 0
        ):
            raise ValueError("placement frame range must be positive")
        if not math.isfinite(float(self.gain)) or not 0.0 <= self.gain <= 2.0:
            raise ValueError("placement gain must be between zero and two")
        if not self.gesture.strip():
            raise ValueError("placement gesture cannot be empty")

    @property
    def end_frame(self) -> int:
        return self.start_frame + self.duration_frames

    def to_dict(self) -> dict[str, Any]:
        return {
            "fragment_id": self.fragment_id,
            "start_frame": self.start_frame,
            "duration_frames": self.duration_frames,
            "end_frame": self.end_frame,
            "reverse": self.reverse,
            "gain": self.gain,
            "gesture": self.gesture,
        }


@dataclass(frozen=True, slots=True)
class FragmentTransition:
    """A bounded equal-power or linear handoff between adjacent placements."""

    from_placement: int
    to_placement: int
    start_frame: int
    end_frame: int
    curve: str = "equal_power"

    def __post_init__(self) -> None:
        values = (self.from_placement, self.to_placement,
                  self.start_frame, self.end_frame)
        if any(isinstance(value, bool) or not isinstance(value, int) for value in values):
            raise ValueError(
                "transition indexes and frame positions must be integers")
        if self.from_placement < 0 or self.to_placement != self.from_placement + 1:
            raise ValueError(
                "a transition must connect adjacent placements in order")
        if self.start_frame < 0 or self.end_frame - self.start_frame < 2:
            raise ValueError(
                "transition must cover at least two output frames")
        if self.curve not in {"equal_power", "linear"}:
            raise ValueError(
                "transition curve must be 'equal_power' or 'linear'")

    @property
    def duration_frames(self) -> int:
        return self.end_frame - self.start_frame

    def to_dict(self) -> dict[str, Any]:
        return {
            "from_placement": self.from_placement,
            "to_placement": self.to_placement,
            "start_frame": self.start_frame,
            "end_frame": self.end_frame,
            "duration_frames": self.duration_frames,
            "curve": self.curve,
        }


@dataclass(frozen=True, slots=True)
class ReassemblyRecipe:
    """Serializable, source-fingerprint-bound audio fragment arrangement."""

    recipe_id: str
    source_id: str
    source_fingerprint: str
    sample_rate: int
    output_frames: int
    mode: str
    seed: int | str
    placements: tuple[FragmentPlacement, ...]
    intentional_gaps: tuple[tuple[int, int], ...]
    rationale: str
    transitions: tuple[FragmentTransition, ...] = ()
    algorithm_version: int = BREAK_GENEALOGY_ALGORITHM_VERSION

    def __post_init__(self) -> None:
        if not self.recipe_id.strip() or not self.source_id.strip():
            raise ValueError("recipe and source IDs cannot be empty")
        if not self.source_fingerprint.strip():
            raise ValueError("source_fingerprint cannot be empty")
        if isinstance(self.sample_rate, bool) or self.sample_rate <= 0:
            raise ValueError("sample_rate must be positive")
        if isinstance(self.output_frames, bool) or self.output_frames <= 0:
            raise ValueError("output_frames must be positive")
        if self.mode not in REASSEMBLY_MODES:
            raise ValueError(f"unknown reassembly mode: {self.mode}")
        if isinstance(self.seed, bool) or not isinstance(self.seed, (int, str)):
            raise ValueError("seed must be an integer or string")
        if isinstance(self.seed, str) and not self.seed.strip():
            raise ValueError("seed cannot be empty")
        if self.algorithm_version != BREAK_GENEALOGY_ALGORITHM_VERSION:
            raise ValueError("unsupported break genealogy algorithm version")
        if not self.rationale.strip():
            raise ValueError("rationale cannot be empty")
        placements = tuple(self.placements)
        if not placements or len(placements) > MAX_REASSEMBLY_PLACEMENTS:
            raise ValueError(
                f"placements must contain 1 to {MAX_REASSEMBLY_PLACEMENTS} items"
            )
        for placement in placements:
            if placement.end_frame > self.output_frames:
                raise ValueError(
                    "placement extends beyond output frame budget")

        transitions = tuple(self.transitions)
        transition_by_pair: dict[tuple[int, int], FragmentTransition] = {}
        for transition in transitions:
            pair = (transition.from_placement, transition.to_placement)
            if transition.to_placement >= len(placements):
                raise ValueError("transition references a missing placement")
            if pair in transition_by_pair:
                raise ValueError("duplicate transition between placements")
            transition_by_pair[pair] = transition

        incoming_overlap = [0] * len(placements)
        outgoing_overlap = [0] * len(placements)
        for index in range(1, len(placements)):
            previous = placements[index - 1]
            current = placements[index]
            if current.start_frame < previous.start_frame:
                raise ValueError(
                    "placements must be ordered by output start frame")
            overlap = previous.end_frame - current.start_frame
            transition = transition_by_pair.get((index - 1, index))
            if overlap > 0:
                if transition is None:
                    raise ValueError(
                        "overlapping placements require an explicit transition")
                if (
                    transition.start_frame != current.start_frame
                    or transition.end_frame != previous.end_frame
                    or transition.duration_frames != overlap
                ):
                    raise ValueError(
                        "transition frame range must exactly match its overlap")
                outgoing_overlap[index - 1] = overlap
                incoming_overlap[index] = overlap
            elif transition is not None:
                raise ValueError(
                    "transition metadata requires overlapping placements")

        for index, placement in enumerate(placements):
            if incoming_overlap[index] + outgoing_overlap[index] > placement.duration_frames:
                raise ValueError(
                    "incoming and outgoing transitions cannot overlap each other")

        gaps = tuple((int(start), int(end))
                     for start, end in self.intentional_gaps)
        for start, end in gaps:
            if start < 0 or end <= start or end > self.output_frames:
                raise ValueError(
                    "intentional gaps must be non-empty output frame ranges")
            if any(
                start < placement.end_frame and end > placement.start_frame
                for placement in placements
            ):
                raise ValueError(
                    "intentional gaps cannot overlap fragment placements")
        object.__setattr__(self, "placements", placements)
        object.__setattr__(self, "intentional_gaps", gaps)
        object.__setattr__(self, "transitions", transitions)

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": "eli_lab_reawarp_break_reassembly_recipe",
            "algorithm_id": BREAK_GENEALOGY_ALGORITHM_ID,
            "algorithm_version": self.algorithm_version,
            "recipe_id": self.recipe_id,
            "source_id": self.source_id,
            "source_fingerprint": self.source_fingerprint,
            "sample_rate": self.sample_rate,
            "output_frames": self.output_frames,
            "mode": self.mode,
            "seed": self.seed,
            "placements": [item.to_dict() for item in self.placements],
            "intentional_gaps": [
                {"start_frame": start, "end_frame": end}
                for start, end in self.intentional_gaps
            ],
            "transitions": [item.to_dict() for item in self.transitions],
            "rationale": self.rationale,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ReassemblyRecipe":
        if data.get("format") != "eli_lab_reawarp_break_reassembly_recipe":
            raise ValueError("unsupported break reassembly recipe format")
        if data.get("algorithm_id") != BREAK_GENEALOGY_ALGORITHM_ID:
            raise ValueError("unsupported break genealogy algorithm")
        return cls(
            recipe_id=str(data["recipe_id"]),
            source_id=str(data["source_id"]),
            source_fingerprint=str(data["source_fingerprint"]),
            sample_rate=int(data["sample_rate"]),
            output_frames=int(data["output_frames"]),
            mode=str(data["mode"]),
            seed=data["seed"],
            placements=tuple(
                FragmentPlacement(
                    fragment_id=str(item["fragment_id"]),
                    start_frame=int(item["start_frame"]),
                    duration_frames=int(item["duration_frames"]),
                    reverse=bool(item.get("reverse", False)),
                    gain=float(item.get("gain", 1.0)),
                    gesture=str(item.get("gesture", "source")),
                )
                for item in data["placements"]
            ),
            intentional_gaps=tuple(
                (int(item["start_frame"]), int(item["end_frame"]))
                for item in data.get("intentional_gaps", ())
            ),
            rationale=str(data["rationale"]),
            transitions=tuple(
                FragmentTransition(
                    from_placement=int(item["from_placement"]),
                    to_placement=int(item["to_placement"]),
                    start_frame=int(item["start_frame"]),
                    end_frame=int(item["end_frame"]),
                    curve=str(item.get("curve", "equal_power")),
                )
                for item in data.get("transitions", ())
            ),
            algorithm_version=int(data.get("algorithm_version", 0)),
        )


@dataclass(frozen=True, slots=True)
class FragmentLineage:
    """One rendered placement and the original source interval behind it."""

    placement_index: int
    fragment_id: str
    ancestry: tuple[str, ...]
    source_start_frame: int
    source_end_frame: int
    output_start_frame: int
    output_end_frame: int
    gesture: str
    reverse: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "placement_index": self.placement_index,
            "fragment_id": self.fragment_id,
            "ancestry": list(self.ancestry),
            "source_start_frame": self.source_start_frame,
            "source_end_frame": self.source_end_frame,
            "output_start_frame": self.output_start_frame,
            "output_end_frame": self.output_end_frame,
            "gesture": self.gesture,
            "reverse": self.reverse,
        }


@dataclass(frozen=True, slots=True)
class ReassemblyResult:
    """Rendered audio, its deterministic recipe and a placement-level lineage map."""

    audio: np.ndarray = field(compare=False, repr=False)
    recipe: ReassemblyRecipe
    lineage: tuple[FragmentLineage, ...]


def _schedule(
    genealogy: BreakGenealogy,
    mode: str,
    seed: int | str,
    sequence: Sequence[tuple[BreakFragment, int, bool, float, str, int]],
    *,
    output_frames: int | None,
    crossfade_frames: int = 0,
    crossfade_curve: str = "equal_power",
) -> ReassemblyRecipe:
    cursor = 0
    placements: list[FragmentPlacement] = []
    gaps: list[tuple[int, int]] = []
    transitions: list[FragmentTransition] = []
    previous_gap_after = 0
    for fragment, duration, reverse, gain, gesture, gap_after in sequence:
        duration = int(duration)
        overlap = 0
        if placements and previous_gap_after == 0 and crossfade_frames:
            proposed_overlap = min(
                crossfade_frames,
                placements[-1].duration_frames // 2,
                duration // 2,
            )
            # Never record a one-frame transition: at that scale it cannot
            # represent a meaningful envelope and would violate recipe bounds.
            overlap = proposed_overlap if proposed_overlap >= 2 else 0
        start_frame = cursor - overlap
        if overlap:
            transitions.append(
                FragmentTransition(
                    from_placement=len(placements) - 1,
                    to_placement=len(placements),
                    start_frame=start_frame,
                    end_frame=cursor,
                    curve=crossfade_curve,
                )
            )
        placements.append(
            FragmentPlacement(
                fragment_id=fragment.fragment_id,
                start_frame=start_frame,
                duration_frames=duration,
                reverse=bool(reverse),
                gain=float(gain),
                gesture=gesture,
            )
        )
        cursor = start_frame + duration
        if gap_after > 0:
            gaps.append((cursor, cursor + int(gap_after)))
            cursor += int(gap_after)
        previous_gap_after = int(gap_after)
    if output_frames is None:
        output_frames = cursor
    if isinstance(output_frames, bool) or not isinstance(output_frames, int):
        raise ValueError("output_frames must be an integer")
    if output_frames < cursor:
        raise ValueError(
            f"output_frames={output_frames} cannot contain the planned "
            f"{cursor} frames; increase the output budget"
        )
    if output_frames <= 0:
        raise ValueError("output_frames must be positive")
    placement_payload = [item.to_dict() for item in placements]
    identity_payload = {
        "source": genealogy.source_fingerprint,
        "mode": mode,
        "seed": str(seed),
        "placements": placement_payload,
        "gaps": gaps,
    }
    if transitions:
        identity_payload["transitions"] = [
            item.to_dict() for item in transitions
        ]
    recipe_identity = json.dumps(
        identity_payload,
        sort_keys=True,
        separators=(",", ":"),
    )
    recipe_id = _stable_id("reassembly", hashlib.sha256(
        recipe_identity.encode("utf-8")
    ).hexdigest())
    rationale = {
        "cutup": (
            "Keep the source opening and ending as recognition anchors while "
            "reordering the internal transient fragments."
        ),
        "fracture": (
            "Rebuild the middle as asymmetric fragment clusters separated by "
            "intentional silence, then return to the source ending."
        ),
        "stutter_return": (
            "Turn one short, high-crest source fragment into an uneven repeated "
            "micro-gesture, leave a gap, then restore the remaining source phrase."
        ),
        "reverse_call": (
            "Let a source fragment state a call and answer it with its reversed "
            "form before the source phrase closes."
        ),
    }[mode]
    return ReassemblyRecipe(
        recipe_id=recipe_id,
        source_id=genealogy.source_id,
        source_fingerprint=genealogy.source_fingerprint,
        sample_rate=genealogy.sample_rate,
        output_frames=output_frames,
        mode=mode,
        seed=seed,
        placements=tuple(placements),
        intentional_gaps=tuple(gaps),
        rationale=rationale,
        transitions=tuple(transitions),
    )


def plan_fragment_reassembly(
    genealogy: BreakGenealogy,
    *,
    mode: str,
    seed: int | str,
    fragment_ids: Sequence[str] | None = None,
    output_frames: int | None = None,
    max_placements: int = 128,
    stutter_repeats: int = 4,
    gap_ms: float = 18.0,
    crossfade_ms: float = 0.0,
    crossfade_curve: str = "equal_power",
) -> ReassemblyRecipe:
    """Create a deterministic audio-fragment arrangement from an actual break.

    Modes are structural gestures, not density presets:
    cutup rearranges inner fragments between fixed source anchors;
    fracture makes two asymmetric clusters separated by negative space;
    stutter_return repeats a short transient fragment before the source returns;
    reverse_call places an inverted copy as an answer to a source fragment.
    """
    if mode not in REASSEMBLY_MODES:
        raise ValueError(f"unknown reassembly mode: {mode}")
    if isinstance(seed, bool) or not isinstance(seed, (int, str)):
        raise ValueError("seed must be an integer or string")
    if isinstance(seed, str) and not seed.strip():
        raise ValueError("seed cannot be empty")
    if isinstance(max_placements, bool) or not isinstance(max_placements, int):
        raise ValueError("max_placements must be an integer")
    if not 1 <= max_placements <= MAX_REASSEMBLY_PLACEMENTS:
        raise ValueError(
            f"max_placements must be between 1 and {MAX_REASSEMBLY_PLACEMENTS}"
        )
    if isinstance(stutter_repeats, bool) or not isinstance(stutter_repeats, int):
        raise ValueError("stutter_repeats must be an integer")
    if not 2 <= stutter_repeats <= 8:
        raise ValueError("stutter_repeats must be between 2 and 8")
    if not math.isfinite(float(gap_ms)) or not 0.0 <= gap_ms <= 250.0:
        raise ValueError("gap_ms must be finite and between zero and 250")
    if isinstance(crossfade_ms, bool) or not math.isfinite(float(crossfade_ms)) or not 0.0 <= crossfade_ms <= 120.0:
        raise ValueError(
            "crossfade_ms must be finite and between zero and 120")
    if crossfade_curve not in {"equal_power", "linear"}:
        raise ValueError("crossfade_curve must be 'equal_power' or 'linear'")
    crossfade_frames = int(
        round(genealogy.sample_rate * crossfade_ms / 1000.0))
    if crossfade_ms > 0.0 and crossfade_frames < 2:
        raise ValueError(
            "crossfade_ms must resolve to at least two frames at this sample rate")

    leaves = genealogy.leaf_fragments
    if fragment_ids is not None:
        requested = tuple(str(item) for item in fragment_ids)
        if len(requested) != len(set(requested)):
            raise ValueError("fragment_ids must be unique")
        leaf_ids = {item.fragment_id for item in leaves}
        missing = set(requested) - leaf_ids
        if missing:
            raise ValueError(
                "fragment_ids must reference current leaf fragments: "
                + ", ".join(sorted(missing))
            )
        selected = [genealogy.fragment(item) for item in requested]
        selected.sort(
            key=lambda item: (item.source_start_frame, item.source_end_frame)
        )
    else:
        selected = list(leaves)
    if len(selected) < 3:
        raise ValueError(
            "reassembly needs at least three leaf fragments; subdivide a source "
            "fragment or use a break with more transients"
        )

    rng = np.random.default_rng(
        derive_seed(
            seed, f"chem03:break-genealogy:v{BREAK_GENEALOGY_ALGORITHM_VERSION}:{mode}")
    )
    head, tail = selected[0], selected[-1]
    middle = selected[1:-1]
    gap_frames = int(round(genealogy.sample_rate * gap_ms / 1000.0))
    sequence: list[tuple[BreakFragment, int, bool, float, str, int]] = []

    if mode == "cutup":
        if len(middle) > 1:
            order = rng.permutation(len(middle)).tolist()
            middle = [middle[index] for index in order]
        ordered = [head, *middle, tail]
        sequence = [
            (item, item.frame_count, False, 1.0, "cutup", 0)
            for item in ordered
        ]
    elif mode == "fracture":
        if len(middle) < 2:
            raise ValueError(
                "fracture mode needs at least four leaf fragments")
        pivot = int(rng.integers(1, len(middle)))
        first_cluster = list(middle[:pivot])
        second_cluster = list(middle[pivot:])
        if len(first_cluster) > 1:
            order = rng.permutation(len(first_cluster)).tolist()
            first_cluster = [first_cluster[index] for index in order]
        if len(second_cluster) > 1:
            order = rng.permutation(len(second_cluster)).tolist()
            second_cluster = [second_cluster[index] for index in order]
        sequence.append((head, head.frame_count, False,
                        1.0, "opening_anchor", 0))
        sequence.extend(
            (item, item.frame_count, False, 1.0, "fracture_cluster_a", 0)
            for item in first_cluster
        )
        sequence[-1] = (*sequence[-1][:-1], gap_frames)
        sequence.extend(
            (item, item.frame_count, bool(index % 2), 1.0, "fracture_cluster_b", 0)
            for index, item in enumerate(second_cluster)
        )
        sequence[-1] = (*sequence[-1][:-1], gap_frames)
        sequence.append(
            (tail, tail.frame_count, False, 1.0, "return_anchor", 0))
    elif mode == "stutter_return":
        if not middle:
            raise ValueError(
                "stutter_return needs at least three leaf fragments")
        transient = max(
            middle,
            key=lambda item: (
                item.crest_factor / math.sqrt(max(1, item.frame_count)),
                item.peak,
                -item.source_start_frame,
            ),
        )
        remaining = [item for item in middle if item.fragment_id !=
                     transient.fragment_id]
        sequence.append((head, head.frame_count, False,
                        1.0, "opening_anchor", 0))
        contour = (1.0, 0.52, 0.78, 0.38, 0.64, 0.46, 0.72, 0.34)
        for index in range(stutter_repeats):
            scale = contour[index]
            duration = max(1, int(round(transient.frame_count * scale)))
            sequence.append(
                (
                    transient,
                    duration,
                    bool(index == stutter_repeats -
                         1 and stutter_repeats >= 3),
                    max(0.35, 1.0 - 0.12 * index),
                    "stutter_return_fragment",
                    0,
                )
            )
        if sequence:
            sequence[-1] = (*sequence[-1][:-1], gap_frames)
        sequence.extend(
            (item, item.frame_count, False, 1.0, "source_return", 0)
            for item in remaining
        )
        sequence.append(
            (tail, tail.frame_count, False, 1.0, "return_anchor", 0))
    else:  # reverse_call
        if not middle:
            raise ValueError(
                "reverse_call needs at least three leaf fragments")
        answer = max(
            middle,
            key=lambda item: (item.crest_factor, item.peak, -
                              item.source_start_frame),
        )
        sequence.append((head, head.frame_count, False,
                        1.0, "opening_anchor", 0))
        for item in middle:
            sequence.append(
                (item, item.frame_count, False, 1.0, "source_call", 0))
            if item.fragment_id == answer.fragment_id:
                sequence.append(
                    (item, item.frame_count, True, 0.88, "reversed_answer", 0)
                )
        sequence.append(
            (tail, tail.frame_count, False, 1.0, "return_anchor", 0))

    if len(sequence) > max_placements:
        raise ValueError(
            f"planned placement count {len(sequence)} exceeds max_placements={max_placements}"
        )
    return _schedule(
        genealogy,
        mode,
        seed,
        sequence,
        output_frames=output_frames,
        crossfade_frames=crossfade_frames,
        crossfade_curve=crossfade_curve,
    )


def _resample_fragment(samples: np.ndarray, target_frames: int) -> np.ndarray:
    source_frames = len(samples)
    if source_frames == target_frames:
        return samples.copy()
    if source_frames == 1:
        return np.repeat(samples, target_frames, axis=0)
    old_positions = np.linspace(0.0, 1.0, source_frames)
    new_positions = np.linspace(0.0, 1.0, target_frames)
    return np.column_stack(
        [
            np.interp(new_positions, old_positions, samples[:, channel])
            for channel in range(samples.shape[1])
        ]
    ).astype(np.float32)


def apply_fragment_reassembly(
    genealogy: BreakGenealogy,
    recipe: ReassemblyRecipe,
    *,
    edge_fade_ms: float = 1.5,
) -> ReassemblyResult:
    """Render a recipe from source regions and return exact placement ancestry."""
    if (
        recipe.source_id != genealogy.source_id
        or recipe.source_fingerprint != genealogy.source_fingerprint
        or recipe.sample_rate != genealogy.sample_rate
    ):
        raise ValueError("stale reassembly recipe: source break has changed")
    if not math.isfinite(float(edge_fade_ms)) or edge_fade_ms < 0.0:
        raise ValueError("edge_fade_ms must be finite and non-negative")
    fragment_map = {item.fragment_id: item for item in genealogy.fragments}
    channels = genealogy.channels
    output = np.zeros((recipe.output_frames, channels), dtype=np.float32)
    fade_budget = int(round(genealogy.sample_rate * edge_fade_ms / 1000.0))
    lineage: list[FragmentLineage] = []
    incoming_transitions = {
        item.to_placement: item for item in recipe.transitions
    }
    outgoing_transitions = {
        item.from_placement: item for item in recipe.transitions
    }

    for index, placement in enumerate(recipe.placements):
        fragment = fragment_map.get(placement.fragment_id)
        if fragment is None:
            raise ValueError(
                f"recipe references missing fragment: {placement.fragment_id}"
            )
        source = genealogy.source_audio[
            fragment.source_start_frame:fragment.source_end_frame
        ]
        if source.ndim == 1:
            source = source[:, None]
        if placement.reverse:
            source = source[::-1]
        rendered = _resample_fragment(source, placement.duration_frames)
        envelope = np.ones(len(rendered), dtype=np.float32)
        incoming = incoming_transitions.get(index)
        outgoing = outgoing_transitions.get(index)

        if incoming is not None:
            fade = incoming.duration_frames
            phase = np.linspace(0.0, 1.0, fade, dtype=np.float32)
            if incoming.curve == "equal_power":
                envelope[:fade] *= np.sin(phase * (np.pi / 2.0))
            else:
                envelope[:fade] *= phase
        elif fade_budget:
            fade = min(fade_budget, len(rendered) // 2)
            if fade:
                envelope[:fade] *= np.linspace(
                    0.0, 1.0, fade, endpoint=False, dtype=np.float32
                )

        if outgoing is not None:
            fade = outgoing.duration_frames
            phase = np.linspace(0.0, 1.0, fade, dtype=np.float32)
            if outgoing.curve == "equal_power":
                envelope[-fade:] *= np.cos(phase * (np.pi / 2.0))
            else:
                envelope[-fade:] *= 1.0 - phase
        elif fade_budget:
            fade = min(fade_budget, len(rendered) // 2)
            if fade:
                envelope[-fade:] *= np.linspace(
                    1.0, 0.0, fade, endpoint=False, dtype=np.float32
                )

        rendered *= envelope[:, None]
        rendered *= np.float32(placement.gain)
        output[placement.start_frame:placement.end_frame] += rendered
        lineage.append(
            FragmentLineage(
                placement_index=index,
                fragment_id=fragment.fragment_id,
                ancestry=genealogy.ancestry(fragment.fragment_id),
                source_start_frame=fragment.source_start_frame,
                source_end_frame=fragment.source_end_frame,
                output_start_frame=placement.start_frame,
                output_end_frame=placement.end_frame,
                gesture=placement.gesture,
                reverse=placement.reverse,
            )
        )

    if genealogy.source_audio.ndim == 1:
        rendered_audio = output[:, 0]
    else:
        rendered_audio = output
    return ReassemblyResult(
        audio=rendered_audio,
        recipe=recipe,
        lineage=tuple(lineage),
    )


def compose_fragment_reassembly(
    genealogy: BreakGenealogy,
    *,
    mode: str,
    seed: int | str,
    fragment_ids: Sequence[str] | None = None,
    output_frames: int | None = None,
    max_placements: int = 128,
    stutter_repeats: int = 4,
    gap_ms: float = 18.0,
    edge_fade_ms: float = 1.5,
    crossfade_ms: float = 0.0,
    crossfade_curve: str = "equal_power",
) -> ReassemblyResult:
    """Plan and render one deterministic source-break reassembly."""
    recipe = plan_fragment_reassembly(
        genealogy,
        mode=mode,
        seed=seed,
        fragment_ids=fragment_ids,
        output_frames=output_frames,
        max_placements=max_placements,
        stutter_repeats=stutter_repeats,
        gap_ms=gap_ms,
        crossfade_ms=crossfade_ms,
        crossfade_curve=crossfade_curve,
    )
    return apply_fragment_reassembly(
        genealogy, recipe, edge_fade_ms=edge_fade_ms
    )
