"""Production facade for source-bound break genealogy and reassembly (M44).

The module validates immutable source windows, fragment ancestry, deterministic
provider identity and output bounds. Research providers supply the actual
fragment analysis/reassembly algorithms.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol

import numpy as np


class UnknownBreakEvolutionProviderError(KeyError):
    """Raised when an audio break evolution provider is not registered."""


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


def _audio(value: Any, name: str) -> np.ndarray:
    samples = np.asarray(value)
    if samples.ndim == 1:
        pass
    elif samples.ndim == 2 and samples.shape[1] in {1, 2}:
        pass
    else:
        raise ValueError(
            f"{name} must be mono or frame-major mono/stereo audio"
        )
    if samples.shape[0] < 1:
        raise ValueError(f"{name} cannot be empty")
    result = np.ascontiguousarray(samples, dtype=np.float32)
    if not np.isfinite(result).all():
        raise ValueError(f"{name} contains non-finite samples")
    return result


def audio_fingerprint(audio: np.ndarray, sample_rate: int) -> str:
    samples = _audio(audio, "audio fingerprint input")
    header = json.dumps(
        {
            "sample_rate": int(sample_rate),
            "shape": list(samples.shape),
            "dtype": "float32",
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("ascii")
    digest = hashlib.sha256()
    digest.update(header)
    digest.update(samples.tobytes(order="C"))
    return digest.hexdigest()


@dataclass(frozen=True, slots=True)
class BreakMutationSpec:
    """Bounded reassembly intent over explicit source frame windows."""

    algorithm_id: str
    algorithm_version: str
    seed: int
    source_windows: tuple[tuple[int, int], ...]
    max_output_frames: int
    recipe: Mapping[str, Any] = field(default_factory=dict)
    parent_lineage: tuple[str, ...] = ()
    schema_version: int = 1

    def __post_init__(self) -> None:
        if self.schema_version != 1:
            raise ValueError(
                f"unsupported break mutation spec schema version: {self.schema_version}"
            )
        object.__setattr__(self, "algorithm_id", _text(
            self.algorithm_id, "algorithm_id"))
        object.__setattr__(
            self, "algorithm_version", _text(
                self.algorithm_version, "algorithm_version")
        )
        if isinstance(self.seed, bool) or not isinstance(self.seed, int) or self.seed < 0:
            raise ValueError(
                "break mutation seed must be a non-negative integer")
        windows = []
        for item in self.source_windows:
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                raise ValueError(
                    "source windows must contain start/end frame pairs")
            start, end = item
            if (
                isinstance(start, bool) or not isinstance(start, int)
                or isinstance(end, bool) or not isinstance(end, int)
                or start < 0 or end <= start
            ):
                raise ValueError(
                    "source windows must be non-empty positive frame ranges")
            windows.append((start, end))
        if not windows:
            raise ValueError(
                "break mutation requires at least one source window")
        if len(windows) != len(set(windows)):
            raise ValueError("source windows must be unique")
        if isinstance(self.max_output_frames, bool) or not isinstance(self.max_output_frames, int) or self.max_output_frames < 1:
            raise ValueError("max_output_frames must be a positive integer")
        object.__setattr__(self, "source_windows", tuple(windows))
        object.__setattr__(
            self,
            "recipe",
            _json_object(self.recipe, "break mutation recipe"),
        )
        lineage = tuple(_text(item, "parent lineage ID")
                        for item in self.parent_lineage)
        if len(lineage) != len(set(lineage)):
            raise ValueError("parent lineage IDs must be unique")
        object.__setattr__(self, "parent_lineage", lineage)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "algorithm_id": self.algorithm_id,
            "algorithm_version": self.algorithm_version,
            "seed": self.seed,
            "source_windows": [list(item) for item in self.source_windows],
            "max_output_frames": self.max_output_frames,
            "recipe": dict(self.recipe),
            "parent_lineage": list(self.parent_lineage),
        }


@dataclass(frozen=True, slots=True)
class BreakFragmentPlacement:
    """One output placement tied to a precise range of the immutable source."""

    fragment_id: str
    source_start_frame: int
    source_end_frame: int
    output_start_frame: int
    output_end_frame: int
    transform: str = "forward"
    placement_id: str = ""
    ancestry: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "fragment_id", _text(
            self.fragment_id, "fragment_id"))
        object.__setattr__(
            self,
            "placement_id",
            _text(
                self.placement_id
                or f"placement-{self.output_start_frame}-{self.output_end_frame}-{self.fragment_id}",
                "placement_id",
            ),
        )
        ancestry = tuple(_text(item, "fragment ancestry ID")
                         for item in self.ancestry)
        if not ancestry:
            ancestry = (self.fragment_id,)
        object.__setattr__(self, "ancestry", ancestry)
        for name in (
            "source_start_frame", "source_end_frame",
            "output_start_frame", "output_end_frame",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} must be a non-negative integer")
        if self.source_end_frame <= self.source_start_frame:
            raise ValueError("fragment source range must be non-empty")
        if self.output_end_frame <= self.output_start_frame:
            raise ValueError("fragment output range must be non-empty")
        object.__setattr__(self, "transform", _text(
            self.transform, "fragment transform"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "placement_id": self.placement_id,
            "fragment_id": self.fragment_id,
            "ancestry": list(self.ancestry),
            "source_start_frame": self.source_start_frame,
            "source_end_frame": self.source_end_frame,
            "output_start_frame": self.output_start_frame,
            "output_end_frame": self.output_end_frame,
            "transform": self.transform,
        }


@dataclass(frozen=True, slots=True)
class BreakEvolutionOutput:
    """Untrusted provider result; the service validates it before returning a candidate."""

    audio: np.ndarray
    placements: tuple[BreakFragmentPlacement, ...]
    diagnostics: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.audio, np.ndarray):
            raise TypeError(
                "break evolution output audio must be a NumPy array")
        placements = tuple(
            item if isinstance(item, BreakFragmentPlacement)
            else BreakFragmentPlacement(**dict(item))
            for item in self.placements
        )
        if not placements:
            raise ValueError(
                "break evolution output requires fragment lineage placements")
        ids = [item.placement_id for item in placements]
        if len(ids) != len(set(ids)):
            raise ValueError(
                "placement IDs must be unique within a reassembly output")
        object.__setattr__(self, "placements", placements)
        object.__setattr__(
            self, "diagnostics", _json_object(
                self.diagnostics, "break diagnostics")
        )


class BreakEvolutionProvider(Protocol):
    """A source-bound fragmentation/reassembly algorithm supplied by chemistry."""

    algorithm_id: str
    algorithm_version: str

    def reassemble(
        self,
        source_audio: np.ndarray,
        sample_rate: int,
        spec: BreakMutationSpec,
        cancel_event: Any | None = None,
    ) -> BreakEvolutionOutput: ...


class BreakEvolutionRegistry:
    """Versioned allow-list of audio break genealogy/reassembly providers."""

    def __init__(self) -> None:
        self._providers: dict[str, BreakEvolutionProvider] = {}

    def register(self, provider: BreakEvolutionProvider) -> None:
        algorithm_id = _text(provider.algorithm_id, "algorithm_id")
        version = _text(provider.algorithm_version, "algorithm_version")
        key = f"{algorithm_id}@{version}"
        if key in self._providers:
            raise ValueError(
                f"break evolution provider already registered: {key}")
        self._providers[key] = provider

    def resolve(self, algorithm_id: str, algorithm_version: str) -> BreakEvolutionProvider:
        key = f"{str(algorithm_id).strip()}@{str(algorithm_version).strip()}"
        provider = self._providers.get(key)
        if provider is None:
            raise UnknownBreakEvolutionProviderError(
                f"unknown break evolution provider: {key}"
            )
        return provider

    def available_algorithms(self) -> tuple[str, ...]:
        return tuple(sorted(self._providers))


@dataclass(frozen=True, slots=True)
class BreakEvolutionCandidate:
    """Immutable source/output hashes and validated fragment-placement ancestry."""

    candidate_id: str
    algorithm_id: str
    algorithm_version: str
    seed: int
    source_sha256: str
    output_sha256: str
    source_sample_rate: int
    output_sample_rate: int
    source_frame_count: int
    output_frame_count: int
    channels: int
    audio: np.ndarray = field(compare=False, repr=False)
    placements: tuple[BreakFragmentPlacement, ...]
    recipe: Mapping[str, Any]
    parent_lineage: tuple[str, ...]
    diagnostics: Mapping[str, Any]

    def __post_init__(self) -> None:
        audio = _audio(self.audio, "break candidate audio").copy()
        if len(audio) != self.output_frame_count:
            raise ValueError(
                "break candidate audio frame count does not match metadata")
        channels = 1 if audio.ndim == 1 else int(audio.shape[1])
        if channels != self.channels:
            raise ValueError(
                "break candidate audio channel count does not match metadata")
        if audio_fingerprint(audio, self.output_sample_rate) != self.output_sha256:
            raise ValueError(
                "break candidate output SHA-256 does not match its audio")
        placements = tuple(self.placements)
        placement_ids = [item.placement_id for item in placements]
        if not placements or len(placement_ids) != len(set(placement_ids)):
            raise ValueError(
                "break candidate placement lineage must be non-empty and unique")
        audio.setflags(write=False)
        object.__setattr__(self, "audio", audio)
        object.__setattr__(self, "placements", placements)
        object.__setattr__(self, "recipe", _json_object(
            self.recipe, "break candidate recipe"))
        object.__setattr__(
            self,
            "parent_lineage",
            tuple(_text(item, "parent lineage ID")
                  for item in self.parent_lineage),
        )
        object.__setattr__(
            self,
            "diagnostics",
            _json_object(self.diagnostics, "break candidate diagnostics"),
        )

    @property
    def fragment_count(self) -> int:
        return len(self.placements)

    def to_dict(self, *, include_audio: bool = False) -> dict[str, Any]:
        data = {
            "candidate_id": self.candidate_id,
            "algorithm_id": self.algorithm_id,
            "algorithm_version": self.algorithm_version,
            "seed": self.seed,
            "source_sha256": self.source_sha256,
            "output_sha256": self.output_sha256,
            "source_sample_rate": self.source_sample_rate,
            "output_sample_rate": self.output_sample_rate,
            "source_frame_count": self.source_frame_count,
            "output_frame_count": self.output_frame_count,
            "channels": self.channels,
            "placements": [item.to_dict() for item in self.placements],
            "recipe": dict(self.recipe),
            "parent_lineage": list(self.parent_lineage),
            "diagnostics": dict(self.diagnostics),
        }
        if include_audio:
            data["audio_shape"] = list(self.audio.shape)
        return data


class BreakEvolutionService:
    """Validate source-bound fragment reassembly proposals from research providers."""

    def __init__(self, registry: BreakEvolutionRegistry | None = None) -> None:
        self.registry = registry or BreakEvolutionRegistry()

    def reassemble(
        self,
        source_audio: np.ndarray,
        sample_rate: int,
        spec: BreakMutationSpec,
        *,
        cancel_event: Any | None = None,
    ) -> BreakEvolutionCandidate:
        if isinstance(sample_rate, bool) or not isinstance(sample_rate, int) or sample_rate <= 0:
            raise ValueError(
                "break evolution sample_rate must be a positive integer")
        if not isinstance(spec, BreakMutationSpec):
            raise TypeError("break evolution spec must be a BreakMutationSpec")
        source = _audio(source_audio, "break evolution source")
        source_hash = audio_fingerprint(source, sample_rate)
        if any(end > len(source) for _start, end in spec.source_windows):
            raise ValueError(
                "source window extends beyond the source audio buffer")
        self._check_cancel(cancel_event, "start")
        provider = self.registry.resolve(
            spec.algorithm_id, spec.algorithm_version)

        provider_source = source.copy()
        provider_source.setflags(write=False)
        provider_source_hash = audio_fingerprint(provider_source, sample_rate)
        result = provider.reassemble(
            provider_source,
            sample_rate,
            spec,
            cancel_event=cancel_event,
        )
        self._check_cancel(cancel_event, "provider")
        if audio_fingerprint(source_audio, sample_rate) != source_hash:
            raise RuntimeError(
                "break evolution provider mutated the original source audio")
        if audio_fingerprint(provider_source, sample_rate) != provider_source_hash:
            raise RuntimeError(
                "break evolution provider mutated source snapshot")
        if not isinstance(result, BreakEvolutionOutput):
            raise TypeError(
                "break evolution provider must return BreakEvolutionOutput")

        output = _audio(result.audio, "break evolution output")
        if np.shares_memory(output, source) or np.shares_memory(output, provider_source):
            raise ValueError(
                "break evolution output must be detached from source audio")
        source_channels = 1 if source.ndim == 1 else source.shape[1]
        output_channels = 1 if output.ndim == 1 else output.shape[1]
        if output_channels != source_channels:
            raise ValueError(
                "break evolution output channel count must match source")
        if len(output) > spec.max_output_frames:
            raise ValueError(
                f"break evolution output frame budget exceeded: {len(output)} > {spec.max_output_frames}"
            )
        for placement in result.placements:
            source_window_contains = any(
                placement.source_start_frame >= start
                and placement.source_end_frame <= end
                for start, end in spec.source_windows
            )
            if not source_window_contains:
                raise ValueError(
                    f"fragment {placement.fragment_id!r} lies outside declared source windows"
                )
            if placement.output_end_frame > len(output):
                raise ValueError(
                    f"fragment {placement.fragment_id!r} lies outside output frames"
                )

        output = np.ascontiguousarray(output, dtype=np.float32)
        output_hash = audio_fingerprint(output, sample_rate)
        candidate_material = {
            "algorithm_id": spec.algorithm_id,
            "algorithm_version": spec.algorithm_version,
            "seed": spec.seed,
            "source_sha256": source_hash,
            "output_sha256": output_hash,
            "recipe": dict(spec.recipe),
            "placements": [item.to_dict() for item in result.placements],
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
        research_recipe = result.diagnostics.get("research_recipe")
        genealogy_manifest = result.diagnostics.get("genealogy")
        candidate_recipe = {
            **dict(spec.recipe),
            "research_recipe": research_recipe,
            "genealogy": genealogy_manifest,
        }
        return BreakEvolutionCandidate(
            candidate_id=candidate_id,
            algorithm_id=spec.algorithm_id,
            algorithm_version=spec.algorithm_version,
            seed=spec.seed,
            source_sha256=source_hash,
            output_sha256=output_hash,
            source_sample_rate=sample_rate,
            output_sample_rate=sample_rate,
            source_frame_count=len(source),
            output_frame_count=len(output),
            channels=source_channels,
            audio=output,
            placements=result.placements,
            recipe=candidate_recipe,
            parent_lineage=spec.parent_lineage,
            diagnostics={
                **dict(result.diagnostics),
                "source_frame_count": len(source),
                "output_frame_count": len(output),
                "source_sha256": source_hash,
                "output_sha256": output_hash,
            },
        )

    @staticmethod
    def _check_cancel(cancel_event: Any | None, boundary: str) -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise RuntimeError(f"break reassembly cancelled at {boundary}")
