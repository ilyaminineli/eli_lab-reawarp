"""Explicit, deterministic procedural sound-source providers.

The registry is intentionally small and static: model IDs and compatibility
aliases are declared in code, never imported dynamically from project data.
All providers render offline using NumPy and honour cooperative cancellation.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any, Mapping, Protocol, Sequence

import numpy as np


class UnknownProceduralSourceError(KeyError):
    """Raised when a procedural source model is not registered."""


@dataclass(frozen=True, slots=True)
class ProceduralRenderResult:
    audio: np.ndarray
    model_id: str
    model_version: str
    seed: int
    diagnostics: Mapping[str, Any]


class ProceduralSourceProvider(Protocol):
    model_id: str
    model_version: str
    aliases: Sequence[str]

    def validate(
        self,
        parameters: Mapping[str, Any],
        context: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]: ...

    def render(
        self,
        *,
        frame_count: int,
        sample_rate: int,
        channels: int,
        seed: int,
        parameters: Mapping[str, Any],
        context: Mapping[str, Any] | None = None,
        cancel_event: Any | None = None,
    ) -> np.ndarray: ...


def _json_object(value: Mapping[str, Any], field_name: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{field_name} must be a JSON object")
    try:
        return json.loads(
            json.dumps(dict(value), ensure_ascii=False, allow_nan=False)
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"{field_name} must contain finite JSON-compatible data"
        ) from exc


def _number(
    value: Any,
    field_name: str,
    low: float,
    high: float,
    *,
    low_open: bool = False,
) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be numeric") from exc
    if not math.isfinite(result):
        raise ValueError(f"{field_name} must be finite")
    if (result <= low if low_open else result < low) or result > high:
        comparator = ">" if low_open else ">="
        raise ValueError(
            f"{field_name} must be {comparator} {low} and <= {high}")
    return result


def _cancelled(cancel_event: Any | None, operation: str) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise RuntimeError(f"procedural source {operation} cancelled")


def _stereo(audio: np.ndarray, channels: int) -> np.ndarray:
    if channels == 1:
        return np.asarray(audio, dtype=np.float32)
    return np.column_stack((audio, audio)).astype(np.float32, copy=False)


class _NoiseProvider:
    model_id = "noise"
    model_version = "1"
    aliases = ("noise", "broadband_noise")
    _allowed = frozenset({"amplitude", "decay_seconds"})

    def validate(
        self,
        parameters: Mapping[str, Any],
        context: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        del context
        values = _json_object(parameters, "noise source parameters")
        unknown = set(values) - self._allowed
        if unknown:
            raise ValueError(
                "unsupported noise source parameter(s): "
                + ", ".join(sorted(unknown))
            )
        values["amplitude"] = _number(
            values.get("amplitude", 1.0), "amplitude", 0.0, 4.0
        )
        values["decay_seconds"] = _number(
            values.get("decay_seconds", 0.2),
            "decay_seconds",
            0.0,
            60.0,
            low_open=True,
        )
        return values

    def render(
        self,
        *,
        frame_count: int,
        sample_rate: int,
        channels: int,
        seed: int,
        parameters: Mapping[str, Any],
        context: Mapping[str, Any] | None = None,
        cancel_event: Any | None = None,
    ) -> np.ndarray:
        del context
        rng = np.random.default_rng(seed)
        output = np.empty(frame_count, dtype=np.float32)
        decay_rate = 1.0 / float(parameters["decay_seconds"])
        amplitude = float(parameters["amplitude"])
        block_size = 32_768
        for start in range(0, frame_count, block_size):
            _cancelled(cancel_event, "noise render")
            end = min(frame_count, start + block_size)
            noise = rng.normal(0.0, 1.0, end - start)
            time = np.arange(start, end, dtype=np.float64) / sample_rate
            output[start:end] = (
                noise * np.exp(-time * decay_rate) * amplitude
            ).astype(np.float32)
        _cancelled(cancel_event, "noise render")
        return _stereo(output, channels)


class _ImpulseProvider(_NoiseProvider):
    model_id = "impulse"
    model_version = "1"
    aliases = ("impulse", "impulse_noise")

    def validate(
        self,
        parameters: Mapping[str, Any],
        context: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        values = super().validate(parameters, context)
        if "decay_seconds" not in parameters:
            values["decay_seconds"] = 1.0 / 18.0
        return values


class _ModalProvider:
    model_id = "modal"
    model_version = "1"
    aliases = (
        "modal",
        "resonant",
        "sine",
        "modal_tail",
        "resonant_tail",
        "sine_tail",
    )
    _allowed = frozenset(
        {"amplitude", "frequency_hz", "partial_ratios",
            "partial_gains", "decay_seconds"}
    )

    def validate(
        self,
        parameters: Mapping[str, Any],
        context: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        del context
        values = _json_object(parameters, "modal source parameters")
        unknown = set(values) - self._allowed
        if unknown:
            raise ValueError(
                "unsupported modal source parameter(s): "
                + ", ".join(sorted(unknown))
            )
        values["amplitude"] = _number(
            values.get("amplitude", 1.0), "amplitude", 0.0, 4.0
        )
        if "frequency_hz" in values:
            values["frequency_hz"] = _number(
                values["frequency_hz"], "frequency_hz", 0.001, 24_000.0
            )
        if "decay_seconds" in values:
            values["decay_seconds"] = _number(
                values["decay_seconds"],
                "decay_seconds",
                0.0,
                60.0,
                low_open=True,
            )
        if "partial_ratios" in values:
            ratios = values["partial_ratios"]
            if not isinstance(ratios, list) or not ratios:
                raise ValueError("partial_ratios must be a non-empty list")
            values["partial_ratios"] = [
                _number(item, "partial ratio", 0.0001, 128.0)
                for item in ratios
            ]
        if "partial_gains" in values:
            gains = values["partial_gains"]
            if not isinstance(gains, list) or not gains:
                raise ValueError("partial_gains must be a non-empty list")
            values["partial_gains"] = [
                _number(item, "partial gain", 0.0, 4.0) for item in gains
            ]
        if (
            "partial_ratios" in values
            and "partial_gains" in values
            and len(values["partial_ratios"]) != len(values["partial_gains"])
        ):
            raise ValueError(
                "partial_ratios and partial_gains must have equal length")
        return values

    def render(
        self,
        *,
        frame_count: int,
        sample_rate: int,
        channels: int,
        seed: int,
        parameters: Mapping[str, Any],
        context: Mapping[str, Any] | None = None,
        cancel_event: Any | None = None,
    ) -> np.ndarray:
        context = dict(context or {})
        pitch_model = context.get("pitch_model", {})
        spectrum = context.get("spectrum", {})
        source_model = str(context.get("source_model", "modal")).casefold()
        frequency = float(
            parameters.get(
                "frequency_hz",
                pitch_model.get("frequency_hz", 220.0)
                if isinstance(pitch_model, Mapping)
                else 220.0,
            )
        )
        partials = spectrum.get("partials", []) if isinstance(
            spectrum, Mapping) else []
        context_ratios = [
            float(item.get("ratio", 1.0))
            for item in partials
            if isinstance(item, Mapping)
        ]
        ratios = parameters.get(
            "partial_ratios", context_ratios or [1.0, 1.414, 2.17])
        gains = parameters.get(
            "partial_gains",
            [1.0 / (index + 1) for index in range(len(ratios))],
        )
        amplitude = float(parameters.get("amplitude", 1.0))
        decay_seconds = parameters.get("decay_seconds")
        if decay_seconds is None and "tail" in source_model:
            decay_seconds = 1.0 / 3.5
        output = np.empty(frame_count, dtype=np.float32)
        block_size = 32_768
        for start in range(0, frame_count, block_size):
            _cancelled(cancel_event, "modal render")
            end = min(frame_count, start + block_size)
            time = np.arange(start, end, dtype=np.float64) / sample_rate
            partial_audio = np.zeros(end - start, dtype=np.float64)
            for ratio, gain in zip(ratios, gains):
                partial_audio += np.sin(2.0 * np.pi *
                                        frequency * ratio * time) * gain
            if decay_seconds is not None:
                partial_audio *= np.exp(-time / float(decay_seconds))
            output[start:end] = (partial_audio * amplitude).astype(np.float32)
        _cancelled(cancel_event, "modal render")
        return _stereo(output, channels)


class ProceduralSourceRegistry:
    """Explicit allow-listed registry for deterministic procedural providers."""

    def __init__(self) -> None:
        self._providers: dict[str, ProceduralSourceProvider] = {}
        self._models: dict[str, ProceduralSourceProvider] = {}

    def register(self, provider: ProceduralSourceProvider) -> None:
        model_id = str(provider.model_id).strip().casefold()
        if not model_id:
            raise ValueError("procedural provider model_id cannot be empty")
        aliases = tuple(
            dict.fromkeys(
                (model_id, *(str(item).strip().casefold()
                 for item in provider.aliases))
            )
        )
        if any(not alias for alias in aliases):
            raise ValueError("procedural provider aliases cannot be empty")
        duplicates = [alias for alias in aliases if alias in self._providers]
        if duplicates:
            raise ValueError(
                "procedural provider alias already registered: "
                + ", ".join(sorted(duplicates))
            )
        version = str(provider.model_version).strip()
        if not version:
            raise ValueError(
                "procedural provider model_version cannot be empty")
        for alias in aliases:
            self._providers[alias] = provider
        self._models[model_id] = provider

    def resolve(self, model_id: str) -> ProceduralSourceProvider:
        key = str(model_id).strip().casefold()
        provider = self._providers.get(key)
        if provider is None:
            raise UnknownProceduralSourceError(
                f"unknown procedural source provider: {model_id!r}"
            )
        return provider

    def available_models(self) -> tuple[dict[str, Any], ...]:
        return tuple(
            {
                "model_id": provider.model_id,
                "model_version": provider.model_version,
                "aliases": tuple(
                    alias for alias, registered in self._providers.items()
                    if registered is provider and alias != provider.model_id
                ),
            }
            for _model_id, provider in sorted(self._models.items())
        )

    def render(
        self,
        model_id: str,
        *,
        frame_count: int,
        sample_rate: int,
        channels: int,
        seed: int,
        parameters: Mapping[str, Any] | None = None,
        context: Mapping[str, Any] | None = None,
        cancel_event: Any | None = None,
    ) -> ProceduralRenderResult:
        if isinstance(frame_count, bool) or not isinstance(frame_count, int) or frame_count <= 0:
            raise ValueError("frame_count must be a positive integer")
        if isinstance(sample_rate, bool) or not isinstance(sample_rate, int) or sample_rate <= 0:
            raise ValueError("sample_rate must be a positive integer")
        if isinstance(channels, bool) or channels not in {1, 2}:
            raise ValueError("channels must be one or two")
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise ValueError("seed must be a non-negative integer")
        _cancelled(cancel_event, "render")
        provider = self.resolve(model_id)
        raw_parameters = _json_object(parameters or {}, "source parameters")
        safe_context = _json_object(context or {}, "source context")
        validated = provider.validate(raw_parameters, safe_context)
        provider_context = dict(safe_context)
        provider_context["requested_model"] = str(model_id)
        audio = np.asarray(
            provider.render(
                frame_count=frame_count,
                sample_rate=sample_rate,
                channels=channels,
                seed=seed,
                parameters=validated,
                context=provider_context,
                cancel_event=cancel_event,
            ),
            dtype=np.float32,
        )
        _cancelled(cancel_event, "render")
        expected_shape = (
            (frame_count,) if channels == 1 else (frame_count, 2)
        )
        if audio.shape != expected_shape:
            raise ValueError(
                f"procedural provider {provider.model_id!r} returned shape "
                f"{audio.shape}; expected {expected_shape}"
            )
        if not np.isfinite(audio).all():
            raise ValueError(
                f"procedural provider {provider.model_id!r} returned non-finite audio"
            )
        audio = np.ascontiguousarray(audio, dtype=np.float32)
        mono = audio if audio.ndim == 1 else audio.mean(
            axis=1, dtype=np.float32)
        peak = float(np.max(np.abs(mono))) if mono.size else 0.0
        rms = float(np.sqrt(np.mean(np.square(mono, dtype=np.float64)))
                    ) if mono.size else 0.0
        diagnostics = {
            "frame_count": frame_count,
            "sample_rate": sample_rate,
            "channels": channels,
            "peak": peak,
            "rms": rms,
            "finite": True,
            "provider_id": provider.model_id,
            "provider_version": provider.model_version,
        }
        return ProceduralRenderResult(
            audio=audio,
            model_id=provider.model_id,
            model_version=provider.model_version,
            seed=seed,
            diagnostics=diagnostics,
        )


def create_default_procedural_source_registry() -> ProceduralSourceRegistry:
    """Build the native provider registry and explicit M31 compatibility aliases."""
    registry = ProceduralSourceRegistry()
    registry.register(_NoiseProvider())
    registry.register(_ImpulseProvider())
    registry.register(_ModalProvider())
    return registry
