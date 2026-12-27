"""M22/M26 Pyo audition integration contracts (mock backend only)."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_PATH = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_PATH not in sys.path:
    sys.path.insert(0, SCRIPTS_PATH)

import numpy as np
import pytest

import reawarp.fx_routing as fx_routing
from reawarp.fx_routing import default_fx_routing
from render_m22_m26_pyo_audition import (
    active_pyo_paths,
    render_project_audition,
    write_audition_bundle,
)


def _fixture():
    sample_rate = 22_050
    frames = sample_rate
    time_axis = np.arange(frames, dtype=np.float32) / sample_rate
    stems = {
        "kick": np.column_stack((
            0.15 * np.sin(2 * np.pi * 58 * time_axis),
            0.15 * np.sin(2 * np.pi * 58 * time_axis),
        )).astype(np.float32),
        "melody": np.column_stack((
            0.07 * np.sin(2 * np.pi * 330 * time_axis),
            0.06 * np.sin(2 * np.pi * 330 * time_axis),
        )).astype(np.float32),
    }
    routing = default_fx_routing(tuple(stems))
    routing["stems"]["melody"]["insert"] = {
        "kind": "preset",
        "preset": "restrained_space",
        "wet": 0.35,
        "tail_seconds": 0.08,
    }
    routing["stems"]["melody"]["sends"] = {"space": 0.0, "echo": 0.0}
    routing["buses"]["space"]["wet"] = 0.0
    routing["buses"]["echo"]["wet"] = 0.0
    return stems, sample_rate, routing


def test_active_pyo_path_detection_requires_an_actual_insert_or_wet_return():
    stems, sample_rate, routing = _fixture()
    active = active_pyo_paths(
        fx_routing.normalise_fx_routing(routing, tuple(stems), sample_rate),
        tuple(stems),
        None,
    )
    assert active["inserts"] == ["melody"]
    assert active["returns"] == []

    routing["stems"]["melody"]["insert"] = {
        "kind": "bypass",
        "wet": 0.0,
        "tail_seconds": 0.0,
    }
    assert active_pyo_paths(
        fx_routing.normalise_fx_routing(routing, tuple(stems), sample_rate),
        tuple(stems),
        None,
    ) == {"inserts": [], "returns": []}


def test_m22_m26_audition_contract_uses_renderer_and_keeps_source_immutable(
    monkeypatch, tmp_path
):
    stems, sample_rate, routing = _fixture()
    originals = {name: audio.copy() for name, audio in stems.items()}
    calls = []

    def deterministic_pyo(audio, sr, *, preset=None, stages=None, wet=1.0, tail_seconds=0.0):
        calls.append((preset, len(audio), tail_seconds))
        source = np.asarray(audio, dtype=np.float32)
        if source.ndim == 1:
            source = source[:, None]
        tail = int(round(tail_seconds * sr))
        out = np.zeros((len(source) + tail, source.shape[1]), dtype=np.float32)
        out[:len(source)] = source * 0.72
        if tail and len(source):
            decay = np.linspace(0.08, 0.0, tail, dtype=np.float32)[:, None]
            out[len(source):] = source[-1:] * decay
        return out

    monkeypatch.setattr(fx_routing, "render_pyo_fx", deterministic_pyo)
    result = render_project_audition(
        stems,
        sample_rate,
        routing,
        bpm=120.0,
    )

    assert calls and calls[0][0] == "restrained_space"
    assert result["pyo_paths"]["inserts"] == ["melody"]
    assert result["pyo_paths"]["returns"] == []
    assert abs(result["level_match"]["rms_delta_db_after"]) < 0.02
    assert result["pyo_stems"]["melody"].shape[0] > len(stems["melody"])
    for name in stems:
        assert np.array_equal(stems[name], originals[name])

    report = write_audition_bundle(
        result,
        tmp_path / "audition",
        sample_rate,
        {
            "backend": "deterministic test stand-in",
            "real_pyo_verified": False,
            "routing_snapshot": routing,
            "automation_snapshot": {"schema_version": 1, "lanes": {}},
        },
    )
    assert report.is_file()
    assert (report.parent / "master_dry_reference.wav").is_file()
    assert (report.parent / "master_pyo_rms_matched.wav").is_file()
    assert (report.parent / "stems_pyo" / "melody.wav").is_file()
    assert (report.parent / "fx_routing_used.json").is_file()
    assert (report.parent / "fx_automation_used.json").is_file()


def test_audition_refuses_to_claim_pyo_when_no_pyo_path_is_enabled():
    stems, sample_rate, routing = _fixture()
    routing["stems"]["melody"]["insert"] = {
        "kind": "bypass",
        "wet": 0.0,
        "tail_seconds": 0.0,
    }
    with pytest.raises(ValueError, match="no active Pyo"):
        render_project_audition(
            stems, sample_rate, routing, bpm=120.0
        )
