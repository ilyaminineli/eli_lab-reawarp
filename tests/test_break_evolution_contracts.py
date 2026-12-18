"""Production-facing M44 audio break reassembly contracts."""

from threading import Event

import numpy as np
import pytest

from reawarp.transforms.break_evolution import (
    BreakEvolutionOutput,
    BreakEvolutionRegistry,
    BreakEvolutionService,
    BreakFragmentPlacement,
    BreakMutationSpec,
    UnknownBreakEvolutionProviderError,
)


def _audio():
    t = np.arange(256, dtype=np.float32) / 8_000
    return np.column_stack((np.sin(2 * np.pi * 110 * t), np.sin(2 * np.pi * 220 * t)))


class ReverseFragments:
    algorithm_id = "test_fragment_reassembly"
    algorithm_version = "1"

    def __init__(self):
        self.calls = 0

    def reassemble(self, source_audio, sample_rate, spec, cancel_event=None):
        self.calls += 1
        if cancel_event is not None and cancel_event.is_set():
            raise RuntimeError("break reassembly cancelled")
        output = np.asarray(source_audio[::-1], dtype=np.float32).copy()
        return BreakEvolutionOutput(
            audio=output,
            placements=(
                BreakFragmentPlacement(
                    fragment_id="fragment-0",
                    source_start_frame=0,
                    source_end_frame=128,
                    output_start_frame=128,
                    output_end_frame=256,
                    transform="reverse",
                ),
                BreakFragmentPlacement(
                    fragment_id="fragment-1",
                    source_start_frame=128,
                    source_end_frame=256,
                    output_start_frame=0,
                    output_end_frame=128,
                    transform="reverse",
                ),
            ),
            diagnostics={"reassembly_mode": "reverse_fixture"},
        )


def _spec(**changes):
    values = {
        "algorithm_id": "test_fragment_reassembly",
        "algorithm_version": "1",
        "seed": 417,
        "source_windows": ((0, 128), (128, 256)),
        "max_output_frames": 512,
        "recipe": {"mode": "reverse_fixture"},
    }
    values.update(changes)
    return BreakMutationSpec(**values)


def _service(provider=None):
    registry = BreakEvolutionRegistry()
    if provider is not None:
        registry.register(provider)
    return BreakEvolutionService(registry)


def test_break_reassembly_preserves_source_and_records_fragment_lineage():
    source = _audio()
    before = source.copy()
    provider = ReverseFragments()

    first = _service(provider).reassemble(source, 8_000, _spec())
    second = _service(provider).reassemble(source, 8_000, _spec())

    assert first.candidate_id == second.candidate_id
    assert first.source_sha256 == second.source_sha256
    assert first.output_sha256 == second.output_sha256
    assert first.audio.dtype == np.float32
    assert first.audio.shape == source.shape
    assert np.isfinite(first.audio).all()
    assert first.fragment_count == 2
    assert first.placements[0].transform == "reverse"
    assert np.array_equal(source, before)
    assert not np.shares_memory(source, first.audio)


def test_break_reassembly_rejects_unregistered_provider():
    with pytest.raises(UnknownBreakEvolutionProviderError, match="unknown"):
        _service().reassemble(_audio(), 8_000, _spec())


def test_break_reassembly_rejects_source_window_outside_buffer():
    with pytest.raises(ValueError, match="source window"):
        _service().reassemble(
            _audio(),
            8_000,
            _spec(source_windows=((0, 300),)),
        )


def test_break_reassembly_rejects_invalid_fragment_ancestry():
    class BadPlacement(ReverseFragments):
        def reassemble(self, source_audio, sample_rate, spec, cancel_event=None):
            output = super().reassemble(source_audio, sample_rate, spec, cancel_event)
            return BreakEvolutionOutput(
                audio=output.audio,
                placements=(
                    BreakFragmentPlacement(
                        fragment_id="bad-fragment",
                        source_start_frame=0,
                        source_end_frame=200,
                        output_start_frame=0,
                        output_end_frame=256,
                        transform="forward",
                    ),
                ),
            )

    with pytest.raises(ValueError, match="outside declared source windows"):
        _service(BadPlacement()).reassemble(_audio(), 8_000, _spec())


def test_break_reassembly_rejects_nonfinite_or_over_budget_output():
    class NaNProvider(ReverseFragments):
        def reassemble(self, source_audio, sample_rate, spec, cancel_event=None):
            output = super().reassemble(source_audio, sample_rate, spec, cancel_event)
            audio = output.audio.copy()
            audio[0, 0] = np.nan
            return BreakEvolutionOutput(
                audio=audio,
                placements=output.placements,
            )

    with pytest.raises(ValueError, match="non-finite"):
        _service(NaNProvider()).reassemble(_audio(), 8_000, _spec())

    class OversizedProvider(ReverseFragments):
        def reassemble(self, source_audio, sample_rate, spec, cancel_event=None):
            output = super().reassemble(source_audio, sample_rate, spec, cancel_event)
            return BreakEvolutionOutput(
                audio=np.concatenate((output.audio, output.audio)),
                placements=(
                    BreakFragmentPlacement(
                        fragment_id="fragment-0",
                        source_start_frame=0,
                        source_end_frame=256,
                        output_start_frame=0,
                        output_end_frame=512,
                        transform="repeat",
                    ),
                ),
            )

    with pytest.raises(ValueError, match="output frame budget"):
        _service(OversizedProvider()).reassemble(
            _audio(), 8_000, _spec(max_output_frames=256)
        )


def test_break_reassembly_detects_provider_mutating_its_source_snapshot():
    class MutatingProvider(ReverseFragments):
        def reassemble(self, source_audio, sample_rate, spec, cancel_event=None):
            source_audio.setflags(write=True)
            source_audio[:] = 0
            return super().reassemble(source_audio, sample_rate, spec, cancel_event)

    source = _audio()
    before = source.copy()
    with pytest.raises(RuntimeError, match="mutated source snapshot"):
        _service(MutatingProvider()).reassemble(source, 8_000, _spec())
    assert np.array_equal(source, before)


def test_break_reassembly_honours_cancellation_before_provider():
    source = _audio()
    provider = ReverseFragments()
    cancelled = Event()
    cancelled.set()

    with pytest.raises(RuntimeError, match="cancelled"):
        _service(provider).reassemble(
            source, 8_000, _spec(), cancel_event=cancelled
        )
    assert provider.calls == 0


def test_break_reassembly_rejects_mismatched_channel_count():
    class MonoProvider(ReverseFragments):
        def reassemble(self, source_audio, sample_rate, spec, cancel_event=None):
            output = super().reassemble(source_audio, sample_rate, spec, cancel_event)
            return BreakEvolutionOutput(
                audio=output.audio.mean(axis=1),
                placements=output.placements,
            )

    with pytest.raises(ValueError, match="channel count"):
        _service(MonoProvider()).reassemble(_audio(), 8_000, _spec())
