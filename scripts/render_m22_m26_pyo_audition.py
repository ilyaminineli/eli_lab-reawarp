"""Render a real Pyo-backed M22/M26 audition from an exported Reawarp project.

Requires the optional Pyo backend:
    python -m pip install -e ".[pyo]"

The NumPy stand-in used by unit tests is never used by this CLI.
"""

from __future__ import annotations

import argparse
import copy
import importlib.metadata
import json
import math
from pathlib import Path
from typing import Any, Mapping

import numpy as np

import reawarp.fx_routing as fx_routing
from reawarp.core.project import ReawarpProject
from reawarp.export.wav import write_wav

from _common import environment_record, match_rms_pair, write_report


def _require_pyo_backend() -> dict[str, str]:
    """Import Pyo and SoundFile now, so this command cannot silently bypass them."""
    try:
        import pyo
    except Exception as exc:
        raise RuntimeError(
            "M22/M26 audition requires the real Pyo backend. Install it with "
            'python -m pip install -e ".[pyo]" and rerun.'
        ) from exc
    try:
        import soundfile  # noqa: F401
    except Exception as exc:
        raise RuntimeError(
            "M22/M26 audition requires SoundFile. Install it with "
            'python -m pip install -e ".[pyo]" and rerun.'
        ) from exc
    try:
        pyo_version = importlib.metadata.version("pyo")
    except importlib.metadata.PackageNotFoundError:
        pyo_version = str(getattr(pyo, "__version__", "unknown"))
    try:
        soundfile_version = importlib.metadata.version("soundfile")
    except importlib.metadata.PackageNotFoundError:
        soundfile_version = str(getattr(soundfile, "__version__", "unknown"))
    return {"pyo": pyo_version, "soundfile": soundfile_version}


def _read_project_json(root: Path) -> dict[str, Any]:
    path = root / "project.json"
    if not path.is_file():
        raise FileNotFoundError(f"not an exported Reawarp project folder: {path}")
    record = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(record, dict):
        raise ValueError("project.json must contain an object")
    return record


def _read_project_payload(
    root: Path,
    project_record: Mapping[str, Any],
    file_key: str,
) -> dict[str, Any] | None:
    relative = project_record.get(file_key)
    if not relative:
        return None
    candidate = Path(str(relative))
    if candidate.is_absolute():
        raise ValueError(f"{file_key} must be a relative project path")
    resolved = (root / candidate).resolve()
    if root.resolve() not in resolved.parents or not resolved.is_file():
        raise ValueError(f"{file_key} is missing or escapes the project folder")
    payload = json.loads(resolved.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{file_key} must contain a JSON object")
    return payload


def _load_project_routing(
    project: ReawarpProject,
    project_record: Mapping[str, Any],
    root: Path,
) -> tuple[dict[str, Any], dict[str, Any] | None, str]:
    route_payload = _read_project_payload(root, project_record, "fx_routing_file")
    automation = _read_project_payload(root, project_record, "fx_automation_file")
    source = "project fx_routing.json"
    if route_payload is None:
        metadata_routing = project.metadata.get("project_fx_routing")
        if isinstance(metadata_routing, dict):
            route_payload = metadata_routing
            source = "project metadata.project_fx_routing"
        else:
            route_payload = fx_routing.routing_defaults_for_project(
                tuple(project.stems)
            )
            source = "role-aware defaults (project has no saved routing)"
    normalized = fx_routing.normalise_fx_routing(
        route_payload, tuple(project.stems), project.sample_rate
    )
    return normalized, automation, source


def _automation_has_positive_value(
    automation: Mapping[str, Any] | None,
    target: str,
) -> bool:
    if not isinstance(automation, Mapping):
        return False
    lanes = automation.get("lanes", {})
    if not isinstance(lanes, Mapping):
        return False
    points = lanes.get(target, ())
    if not isinstance(points, (list, tuple)):
        return False
    return any(
        isinstance(point, Mapping)
        and isinstance(point.get("value"), (int, float))
        and not isinstance(point.get("value"), bool)
        and math.isfinite(float(point["value"]))
        and float(point["value"]) > 0.0
        for point in points
    )


def active_pyo_paths(
    routing: Mapping[str, Any],
    stem_names: tuple[str, ...],
    automation: Mapping[str, Any] | None,
) -> dict[str, list[str]]:
    """Return insert and auxiliary paths that can invoke the Pyo renderer."""
    stems = routing["stems"]
    solo_active = any(
        bool(stems[name]["solo"]) and not bool(stems[name]["mute"])
        for name in stem_names
    )
    audible = {
        name
        for name in stem_names
        if not stems[name]["mute"]
        and (not solo_active or stems[name]["solo"])
    }

    inserts = []
    for name in stem_names:
        if name not in audible:
            continue
        chain = stems[name]["insert"]
        animated_open = _automation_has_positive_value(
            automation, f"stem.{name}.insert_wet"
        )
        if (
            chain["kind"] != "bypass"
            and (float(chain["wet"]) > 0.0 or animated_open)
        ):
            inserts.append(name)

    returns = []
    for bus in fx_routing.FX_BUSES:
        bus_record = routing["buses"][bus]
        bus_open = (
            float(bus_record["wet"]) > 0.0
            or _automation_has_positive_value(automation, f"bus.{bus}.wet")
        )
        if not bus_open:
            continue
        send_open = any(
            float(stems[name]["sends"][bus]) > 0.0
            or _automation_has_positive_value(
                automation, f"stem.{name}.send.{bus}"
            )
            for name in audible
        )
        if send_open:
            returns.append(bus)
    return {"inserts": inserts, "returns": returns}


def _dry_reference_routing(
    routing: Mapping[str, Any],
) -> dict[str, Any]:
    """Keep project fader/pan/mute/solo while removing every FX path."""
    result = copy.deepcopy(dict(routing))
    result["sidechains"] = []
    for stem in result["stems"].values():
        stem["insert"] = {
            "kind": "bypass",
            "wet": 0.0,
            "tail_seconds": 0.0,
        }
        stem["sends"] = {"space": 0.0, "echo": 0.0}
    for bus in result["buses"].values():
        bus["wet"] = 0.0
        bus["tail_seconds"] = 0.0
        bus["delay_sync"] = "off"
    return result


def render_project_audition(
    stems: Mapping[str, np.ndarray],
    sample_rate: int,
    routing: Mapping[str, Any],
    *,
    bpm: float,
    automation: Mapping[str, Any] | None = None,
    peak_ceiling: float = 0.98,
) -> dict[str, Any]:
    """Render Pyo FX and a dry control using the same project mix controls."""
    stem_names = tuple(stems)
    if not stem_names:
        raise ValueError("project contains no source stems")
    normalized = fx_routing.normalise_fx_routing(
        routing, stem_names, int(sample_rate)
    )
    pyo_paths = active_pyo_paths(normalized, stem_names, automation)
    if not pyo_paths["inserts"] and not pyo_paths["returns"]:
        raise ValueError(
            "the project has no active Pyo insert or wet return. Enable at least "
            "one non-bypassed per-stem insert or a send feeding a wet SPACE/ECHO bus."
        )

    source_copy = {
        name: np.asarray(audio, dtype=np.float32).copy()
        for name, audio in stems.items()
    }
    processed, pyo_metadata = fx_routing.render_fx_routing(
        source_copy,
        int(sample_rate),
        normalized,
        bpm=float(bpm),
        automation=automation,
    )
    dry_routing = _dry_reference_routing(normalized)
    dry_processed, dry_metadata = fx_routing.render_fx_routing(
        source_copy,
        int(sample_rate),
        dry_routing,
        bpm=float(bpm),
        automation=None,
    )

    pyo_returns = pyo_metadata.get("bus_returns_audio", {})
    dry_returns = dry_metadata.get("bus_returns_audio", {})
    dry_master = fx_routing.render_master_with_returns(
        dry_processed,
        dry_returns,
        master_wet=float(normalized["master_wet"]),
    )
    pyo_master = fx_routing.render_master_with_returns(
        processed,
        pyo_returns,
        master_wet=float(normalized["master_wet"]),
    )
    dry_matched, pyo_matched, level_match = match_rms_pair(
        dry_master,
        pyo_master,
        peak_ceiling=peak_ceiling,
    )

    # The renderer is expected to work from copies; guard that contract here.
    for name in stem_names:
        if not np.array_equal(stems[name], source_copy[name]):
            raise RuntimeError(f"Pyo routing mutated source stem {name!r}")
    for name, audio in processed.items():
        if not np.isfinite(audio).all():
            raise RuntimeError(f"Pyo routed stem {name!r} contains non-finite audio")
    for bus, audio in pyo_returns.items():
        if not np.isfinite(audio).all():
            raise RuntimeError(f"Pyo {bus} return contains non-finite audio")

    return {
        "dry_master": dry_matched,
        "pyo_master": pyo_matched,
        "dry_stems": dry_processed,
        "pyo_stems": processed,
        "pyo_returns": pyo_returns,
        "level_match": level_match,
        "pyo_paths": pyo_paths,
        "metadata": {
            "routing_mode": pyo_metadata.get("routing_mode"),
            "rendered_returns": pyo_metadata.get("rendered_returns", []),
            "active_send_stems_by_bus": pyo_metadata.get(
                "active_send_stems_by_bus", {}
            ),
            "tails": pyo_metadata.get("tails", {}),
            "meters": pyo_metadata.get("meters", {}),
            "sidechain_summaries": pyo_metadata.get(
                "sidechain_summaries", []
            ),
        },
    }


def write_audition_bundle(
    result: Mapping[str, Any],
    output: Path,
    sample_rate: int,
    report: Mapping[str, Any],
) -> Path:
    """Write matched masters, rendered stems, wet returns and one JSON report."""
    output.mkdir(parents=True, exist_ok=True)
    write_wav(output / "master_dry_reference.wav", result["dry_master"], sample_rate)
    write_wav(
        output / "master_pyo_rms_matched.wav",
        result["pyo_master"],
        sample_rate,
    )
    for folder, collection in (
        ("stems_dry", result["dry_stems"]),
        ("stems_pyo", result["pyo_stems"]),
        ("returns_pyo", result["pyo_returns"]),
    ):
        destination = output / folder
        destination.mkdir(parents=True, exist_ok=True)
        for name, audio in collection.items():
            write_wav(destination / f"{name}.wav", audio, sample_rate)
    payload = dict(report)
    routing_snapshot = payload.get("routing_snapshot")
    automation_snapshot = payload.get("automation_snapshot")
    if isinstance(routing_snapshot, dict):
        write_report(output / "fx_routing_used.json", routing_snapshot)
    if isinstance(automation_snapshot, dict):
        write_report(output / "fx_automation_used.json", automation_snapshot)
    payload["pyo_paths"] = result["pyo_paths"]
    payload["render_metadata"] = result["metadata"]
    payload["level_match"] = result["level_match"]
    payload["files"] = {
        "routing_snapshot": (
            "fx_routing_used.json" if isinstance(routing_snapshot, dict) else None
        ),
        "automation_snapshot": (
            "fx_automation_used.json"
            if isinstance(automation_snapshot, dict) else None
        ),
    }
    return write_report(output / "m22_m26_pyo_audition_report.json", payload)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--peak-ceiling", type=float, default=0.98)
    args = parser.parse_args()

    pyo_versions = _require_pyo_backend()
    root = args.project.expanduser().resolve()
    record = _read_project_json(root)
    project = ReawarpProject.load(root)
    routing, automation, routing_source = _load_project_routing(
        project, record, root
    )
    result = render_project_audition(
        project.stems,
        project.sample_rate,
        routing,
        bpm=float(project.config.bpm),
        automation=automation,
        peak_ceiling=args.peak_ceiling,
    )
    report = {
        "benchmark": "m22_m26_real_pyo_project_audition",
        "schema_version": 1,
        "backend": "Pyo offline renderer (required and imported successfully)",
        "pyo_versions": pyo_versions,
        "environment": environment_record(),
        "project_path": str(root),
        "sample_rate": project.sample_rate,
        "source_duration_seconds": project.duration,
        "bpm": float(project.config.bpm),
        "routing_source": routing_source,
        "automation_loaded": automation is not None,
        "peak_ceiling": float(args.peak_ceiling),
        "source_stems": list(project.stems),
        "routing_snapshot": routing,
        "automation_snapshot": automation,
    }
    report_path = write_audition_bundle(
        result, args.output.expanduser(), project.sample_rate, report
    )
    print(
        "M22/M26 real-Pyo audition rendered · "
        f"{len(project.stems)} source stems · "
        f"{len(result['pyo_paths']['inserts'])} Pyo inserts · "
        f"{len(result['pyo_paths']['returns'])} Pyo returns · "
        f"{result['level_match']['rms_delta_db_after']:+.4f} dB RMS mismatch · "
        f"report {report_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
