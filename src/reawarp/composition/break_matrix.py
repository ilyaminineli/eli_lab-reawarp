"""Balanced, reproducible family-wide source-break listening matrices."""
from __future__ import annotations

import csv
import html
import json
import math
import re
import statistics
from pathlib import Path
from typing import Any, Sequence

from reawarp.composition.break_lab import run_source_break_listening_lab
from reawarp.samples.catalog import BundledBreak, break_family_counts, discover_bundled_breaks

MATRIX_VERSION = 1
MATRIX_TRACKS = (
    "source_reference", "cutup", "fracture", "stutter_return",
    "reverse_call", "cutup_crossfade",
)
TRACK_LABELS = {
    "source_reference": "Source reference",
    "cutup": "Cutup",
    "fracture": "Fracture",
    "stutter_return": "Stutter return",
    "reverse_call": "Reverse call",
    "cutup_crossfade": "Cutup crossfade",
}
CSV_FIELDS = (
    "family", "variant", "source", "source_fingerprint", "sample_rate",
    "source_duration_seconds", "source_fragment_count", "median_fragment_ms",
    "fragment_duration_cv", "mode", "render_file", "render_duration_seconds",
    "placement_count", "gap_ms", "transition_count", "active_rms_dbfs",
    "level_delta_db", "match_status", "error",
)


def select_balanced_breaks(
    records: Sequence[BundledBreak],
    *,
    per_family: int | None = 3,
    families: Sequence[str] | None = None,
) -> list[BundledBreak]:
    """Select evenly spaced variants; three selects first, middle and last."""
    if per_family is not None and (
        isinstance(per_family, bool) or not isinstance(
            per_family, int) or per_family < 1
    ):
        raise ValueError("per_family must be a positive integer or None")
    requested = {str(item).casefold()
                 for item in families} if families else None
    grouped: dict[str, list[BundledBreak]] = {}
    for record in records:
        if requested is None or record.family.casefold() in requested:
            grouped.setdefault(record.family, []).append(record)
    if requested is not None:
        missing = sorted(requested - {name.casefold() for name in grouped})
        if missing:
            raise ValueError("unknown break family: " + ", ".join(missing))

    selected: list[BundledBreak] = []
    for family in sorted(grouped, key=str.casefold):
        items = sorted(
            grouped[family],
            key=lambda item: (item.variant if item.variant is not None else 0,
                              item.path.name.casefold()),
        )
        count = len(items) if per_family is None else min(
            per_family, len(items))
        if count == len(items):
            indexes = list(range(len(items)))
        elif count == 1:
            indexes = [len(items) // 2]
        else:
            indexes = [
                int(math.floor(i * (len(items) - 1) / (count - 1) + 0.5))
                for i in range(count)
            ]
        selected.extend(items[index] for index in indexes)
    return selected


def _safe_component(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(value)).strip("._") or "source"


def _duration_statistics(fragments: list[dict[str, Any]]) -> dict[str, float]:
    values = [
        float(item.get("duration_ms", 0.0))
        for item in fragments
        if math.isfinite(float(item.get("duration_ms", 0.0)))
        and float(item.get("duration_ms", 0.0)) > 0.0
    ]
    if not values:
        return {
            "median_fragment_ms": 0.0, "mean_fragment_ms": 0.0,
            "max_fragment_ms": 0.0, "fragment_duration_cv": 0.0,
        }
    mean_value = statistics.fmean(values)
    deviation = statistics.pstdev(values) if len(values) > 1 else 0.0
    return {
        "median_fragment_ms": float(statistics.median(values)),
        "mean_fragment_ms": float(mean_value),
        "max_fragment_ms": float(max(values)),
        "fragment_duration_cv": float(deviation / mean_value) if mean_value > 1e-12 else 0.0,
    }


def _track_row(
    *, family: str, variant: int | None, source: str, fingerprint: str,
    source_rate: int, source_duration: float, fragment_count: int,
    duration_stats: dict[str, float], track: dict[str, Any] | None = None,
    render_file: str = "", error: str = "",
) -> dict[str, Any]:
    common = {
        "family": family, "variant": variant, "source": source,
        "source_fingerprint": fingerprint, "sample_rate": source_rate,
        "source_duration_seconds": source_duration,
        "source_fragment_count": fragment_count, **duration_stats,
    }
    if track is None:
        return {
            **common, "mode": "failed", "render_file": "",
            "render_duration_seconds": 0.0, "placement_count": 0,
            "gap_ms": 0.0, "transition_count": 0, "active_rms_dbfs": -240.0,
            "level_delta_db": 0.0, "match_status": "failed", "error": error,
        }
    level = track.get("level", {})
    gap_frames = sum(
        max(0, int(pair[1]) - int(pair[0]))
        for pair in track.get("gaps", [])
        if isinstance(pair, (list, tuple)) and len(pair) >= 2
    )
    return {
        **common, "mode": str(track.get("mode", "")), "render_file": render_file,
        "render_duration_seconds": float(track.get("duration_seconds", 0.0)),
        "placement_count": len(track.get("segments", [])),
        "gap_ms": gap_frames / source_rate * 1000.0 if source_rate else 0.0,
        "transition_count": len(track.get("transitions", [])),
        "active_rms_dbfs": float(level.get("active_rms_dbfs", -240.0)),
        "level_delta_db": float(level.get("level_delta_db", 0.0)),
        "match_status": str(level.get("match_status", "unknown")), "error": "",
    }


def _aggregate_family_rows(
    family: str, source_records: list[dict[str, Any]], rows: list[dict[str, Any]]
) -> dict[str, Any]:
    successful = [
        item for item in source_records if item["status"] == "rendered"]
    per_mode: dict[str, Any] = {}
    for mode in MATRIX_TRACKS:
        mode_rows = [
            item for item in rows
            if item["family"] == family and item["mode"] == mode
        ]
        if not mode_rows:
            continue
        deltas = [abs(float(item["level_delta_db"])) for item in mode_rows]
        per_mode[mode] = {
            "label": TRACK_LABELS[mode],
            "recordings": len(mode_rows),
            "matched_fraction": sum(
                item["match_status"] in ("matched", "reference") for item in mode_rows
            ) / len(mode_rows),
            "mean_absolute_level_delta_db": statistics.fmean(deltas),
            "max_absolute_level_delta_db": max(deltas),
            "mean_placement_count": statistics.fmean(
                float(item["placement_count"]) for item in mode_rows
            ),
            "mean_gap_ms": statistics.fmean(float(item["gap_ms"]) for item in mode_rows),
            "mean_transition_count": statistics.fmean(
                float(item["transition_count"]) for item in mode_rows
            ),
        }
    counts = [int(item["source_features"]["fragment_count"])
              for item in successful]
    medians = [
        float(item["source_features"]["median_fragment_ms"]) for item in successful
    ]
    cvs = [
        float(item["source_features"]["fragment_duration_cv"]) for item in successful
    ]
    return {
        "family": family,
        "selected_count": len(source_records),
        "rendered_count": len(successful),
        "failed_count": len(source_records) - len(successful),
        "mean_fragment_count": statistics.fmean(counts) if counts else 0.0,
        "median_fragment_count": float(statistics.median(counts)) if counts else 0.0,
        "mean_median_fragment_ms": statistics.fmean(medians) if medians else 0.0,
        "mean_fragment_duration_cv": statistics.fmean(cvs) if cvs else 0.0,
        "per_mode": per_mode,
    }


def _write_matrix_html(
    destination: Path, *, settings: dict[str, Any], selection: dict[str, Any],
    sources: list[dict[str, Any]], family_summary: dict[str, Any],
) -> None:
    family_sections: list[str] = []
    for family in sorted(family_summary, key=str.casefold):
        summary = family_summary[family]
        mode_heads = "".join(
            f"<th>{html.escape(TRACK_LABELS[mode])}</th>" for mode in MATRIX_TRACKS
        )
        metrics = []
        for mode in MATRIX_TRACKS:
            details = summary["per_mode"].get(mode)
            if details:
                metrics.append(
                    "<tr>"
                    f"<td>{html.escape(TRACK_LABELS[mode])}</td>"
                    f"<td>{details['matched_fraction'] * 100:.0f}%</td>"
                    f"<td>{details['mean_absolute_level_delta_db']:.2f} dB</td>"
                    f"<td>{details['mean_placement_count']:.1f}</td>"
                    f"<td>{details['mean_gap_ms']:.1f} ms</td>"
                    f"<td>{details['mean_transition_count']:.1f}</td>"
                    "</tr>"
                )
        cards = []
        for sample in [item for item in sources if item["family"] == family]:
            variant = sample["catalog"].get("variant")
            identifier = (
                f"{family} / {int(variant):02d}"
                if variant is not None else sample["source_name"]
            )
            if sample["status"] != "rendered":
                cards.append(
                    "<article class='sample failed'>"
                    f"<h3>{html.escape(identifier)} · unavailable</h3>"
                    f"<p>{html.escape(sample.get('error', 'Unknown render failure'))}</p>"
                    "</article>"
                )
                continue
            feature = sample["source_features"]
            audio_cells = []
            for mode in MATRIX_TRACKS:
                track = sample["tracks"].get(mode)
                if not track:
                    audio_cells.append("<td>—</td>")
                    continue
                src = html.escape(track["relative_audio"], quote=True)
                audio_cells.append(
                    "<td><div class='audio-cell'>"
                    f"<small>{html.escape(TRACK_LABELS[mode])}</small>"
                    f"<audio controls preload='none' src='{src}'></audio>"
                    "</div></td>"
                )
            report = html.escape(sample["relative_report"], quote=True)
            cards.append(
                "<article class='sample'>"
                "<div class='sample-head'>"
                f"<h3>{html.escape(identifier)} · {html.escape(sample['source_name'])}</h3>"
                f"<a href='{report}'>Open fragment map and lineage report ↗</a>"
                "</div>"
                "<p class='stats'>"
                f"{feature['sample_rate']:,} Hz · {feature['duration_seconds']:.3f} s · "
                f"{feature['fragment_count']} fragments · "
                f"median cut {feature['median_fragment_ms']:.1f} ms · "
                f"duration CV {feature['fragment_duration_cv']:.2f}"
                "</p><div class='table-wrap'><table><thead><tr>"
                f"<th>Source</th>{mode_heads}"
                "</tr></thead><tbody><tr><td>Matched reference + transformations</td>"
                + "".join(audio_cells) +
                "</tr></tbody></table></div></article>"
            )
        metric_rows = "".join(metrics)
        family_sections.append(
            "<section class='family'>"
            f"<h2>{html.escape(family)} "
            f"<span>{summary['rendered_count']}/{summary['selected_count']} rendered</span></h2>"
            "<div class='family-metrics'>"
            f"<div><b>{summary['mean_fragment_count']:.1f}</b><small>mean fragments / source</small></div>"
            f"<div><b>{summary['mean_median_fragment_ms']:.1f} ms</b><small>mean source median cut</small></div>"
            f"<div><b>{summary['mean_fragment_duration_cv']:.2f}</b><small>mean fragment-duration CV</small></div>"
            "</div><div class='table-wrap'><table><thead><tr>"
            "<th>Render</th><th>Level matched</th><th>Mean |Δ| RMS</th>"
            "<th>Mean placements</th><th>Mean intentional gaps</th><th>Mean overlaps</th>"
            f"</tr></thead><tbody>{metric_rows}</tbody></table></div>"
            + "".join(cards) + "</section>"
        )
    settings_text = ", ".join(
        f"{html.escape(str(key))}: {html.escape(str(value))}"
        for key, value in settings.items()
    )
    selection_text = (
        "all recordings" if selection["per_family"] is None
        else f"{selection['per_family']} evenly spaced recordings per family"
    )
    body = "".join(family_sections) or "<p>No recordings were selected.</p>"
    document = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>REAWARP — Break Family Audition Matrix</title>
<style>
:root{{color-scheme:dark;--bg:#101114;--panel:#191b20;--panel2:#20232a;--line:#343842;--ink:#eceef2;--muted:#a0a6b2;--accent:#c8f36a}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:14px/1.55 Inter,ui-sans-serif,system-ui,sans-serif}}
main{{max-width:1480px;margin:0 auto;padding:30px 22px 64px}}h1{{font-size:clamp(25px,4vw,38px);letter-spacing:-.04em;margin:0 0 6px}}h2{{font-size:21px;margin:0 0 12px}}h3{{font-size:15px;margin:0}}p{{margin:7px 0}}small{{color:var(--muted)}}.hero{{border-bottom:1px solid var(--line);padding-bottom:22px;margin-bottom:22px}}.eyebrow{{color:var(--accent);font-size:11px;letter-spacing:.14em;font-weight:700}}.meta{{color:var(--muted);font-size:12px;margin-top:12px}}
.family{{margin:30px 0}}.family h2 span{{color:var(--muted);font-size:12px;font-weight:400;margin-left:8px}}
.family-metrics{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:12px 0}}.family-metrics>div,.sample{{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px}}.family-metrics b{{display:block;font-size:19px;font-variant-numeric:tabular-nums}}.family-metrics small{{font-size:11px}}
.table-wrap{{overflow-x:auto;border:1px solid var(--line);border-radius:8px;margin:10px 0}}table{{width:100%;border-collapse:collapse;min-width:760px;font-size:12px}}th,td{{padding:9px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}}th{{color:var(--muted);font-weight:600;background:var(--panel2)}}tr:last-child td{{border-bottom:0}}
.sample{{margin:12px 0}}.sample-head{{display:flex;gap:10px;align-items:center;justify-content:space-between;flex-wrap:wrap}}a{{color:var(--accent)}}.stats{{color:var(--muted);font-size:12px}}.audio-cell{{min-width:190px}}.audio-cell small{{display:block;margin-bottom:4px}}audio{{width:190px;height:34px}}.failed{{border-color:#8c5555}}.note{{max-width:1000px;color:var(--muted);font-size:12px;margin-top:14px}}
@media(max-width:640px){{main{{padding:22px 12px 40px}}.family-metrics{{grid-template-columns:1fr}}.sample-head{{align-items:flex-start}}}}
</style></head><body><main>
<header class="hero">
<div class="eyebrow">ELI LAB · REAWARP / 再変形 · CHEM-03</div>
<h1>Break Family Audition Matrix</h1>
<p>One fixed analysis profile across the selected source recordings. Six level-matched listens per source, with fragment maps and source lineage one click away.</p>
<div class="meta">{len(sources)} selected · {sum(item['status'] == 'rendered' for item in sources)} rendered · {html.escape(selection_text)} · root seed {html.escape(str(selection['seed']))}</div>
<p class="note">Each transformation is matched to its own source reference using the same active-frame RMS gate, peak ceiling and makeup-gain cap. Original breaks are not normalised against one another, so source-family level differences remain intact. These summaries are technical diagnostics, not an automatic musical-quality ranking.</p>
<p class="note"><b>Shared settings:</b> {settings_text}</p></header>
{body}
<footer class="note">Machine-readable results: <a href="matrix.json">matrix.json</a> · <a href="matrix.csv">matrix.csv</a> · <a href="family_summary.json">family_summary.json</a></footer>
</main></body></html>"""
    destination.write_text(document, encoding="utf-8")


def run_break_family_matrix(
    output_dir: str | Path,
    *,
    per_family: int | None = 3,
    families: Sequence[str] | None = None,
    seed: int | str = 4312,
    threshold: float = 0.18,
    min_interval_ms: float = 28.0,
    max_fragments: int = 64,
    gap_ms: float = 22.0,
    stutter_repeats: int = 4,
    handoff_crossfade_ms: float = 8.0,
    peak_ceiling_dbfs: float = -1.0,
    max_makeup_gain_db: float = 12.0,
    gate_db: float = -48.0,
    bit_depth: int = 24,
    sample_root: str | Path | None = None,
) -> dict[str, Any]:
    """Render a balanced matrix with the existing per-source six-track lab."""
    records = discover_bundled_breaks(sample_root)
    if not records:
        raise ValueError(
            "no bundled PCM break recordings were found under samples/Breaks")
    selected = select_balanced_breaks(
        records, per_family=per_family, families=families)
    if not selected:
        raise ValueError(
            "the requested family selection contains no break recordings")

    destination = Path(output_dir).expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    settings: dict[str, Any] = {
        "threshold": threshold, "min_interval_ms": min_interval_ms,
        "max_fragments": max_fragments, "gap_ms": gap_ms,
        "stutter_repeats": stutter_repeats,
        "handoff_crossfade_ms": handoff_crossfade_ms,
        "peak_ceiling_dbfs": peak_ceiling_dbfs,
        "max_makeup_gain_db": max_makeup_gain_db,
        "gate_db": gate_db, "bit_depth": bit_depth,
    }
    selection = {
        "per_family": per_family,
        "families": list(families) if families else None,
        "seed": seed,
        "selected_count": len(selected),
        "available_family_counts": break_family_counts(sample_root),
    }

    source_records: list[dict[str, Any]] = []
    csv_rows: list[dict[str, Any]] = []
    for item in selected:
        source_output = (
            destination / "sources" / _safe_component(item.family)
            / _safe_component(item.path.stem)
        )
        source_record: dict[str, Any] = {
            "family": item.family, "source_name": item.path.name,
            "catalog": item.catalog_metadata(), "status": "pending",
            "source_features": {}, "tracks": {},
        }
        try:
            result = run_source_break_listening_lab(
                item.path, source_output, seed=seed,
                threshold=threshold, min_interval_ms=min_interval_ms,
                max_fragments=max_fragments, gap_ms=gap_ms,
                stutter_repeats=stutter_repeats,
                handoff_crossfade_ms=handoff_crossfade_ms,
                peak_ceiling_dbfs=peak_ceiling_dbfs,
                max_makeup_gain_db=max_makeup_gain_db, gate_db=gate_db,
                bit_depth=bit_depth, source_catalog=item.catalog_metadata(),
            )
            manifest = json.loads(
                Path(result["manifest_path"]).read_text(encoding="utf-8")
            )
            if len(result["tracks"]) != len(MATRIX_TRACKS):
                raise ValueError(
                    f"expected {len(MATRIX_TRACKS)} lab renders, got {len(result['tracks'])}"
                )
            source = manifest["source"]
            fragments = list(manifest.get("fragments", []))
            duration_stats = _duration_statistics(fragments)
            features = {
                "sample_rate": int(source["sample_rate"]),
                "duration_seconds": float(source["duration_seconds"]),
                "frame_count": int(source["frame_count"]),
                "channels": int(source["channels"]),
                "fragment_count": len(fragments),
                **duration_stats,
                "target_active_rms_dbfs": float(
                    manifest["level_matching"]["target_active_rms_dbfs"]
                ),
            }
            source_record.update({
                "status": "rendered",
                "source_fingerprint": str(result["source_fingerprint"]),
                "source_features": features,
                "output_dir": source_output.relative_to(destination).as_posix(),
                "relative_report": Path(result["report_path"]).relative_to(destination).as_posix(),
                "relative_manifest": Path(result["manifest_path"]).relative_to(destination).as_posix(),
                "tracks": {},
            })
            for track in result["tracks"]:
                mode = str(track["mode"])
                relative_audio = (
                    source_output / str(track["filename"])
                ).relative_to(destination).as_posix()
                source_record["tracks"][mode] = {
                    "label": track["label"],
                    "relative_audio": relative_audio,
                    "duration_seconds": float(track["duration_seconds"]),
                }
                csv_rows.append(_track_row(
                    family=item.family, variant=item.variant,
                    source=item.relative_path,
                    fingerprint=str(result["source_fingerprint"]),
                    source_rate=int(source["sample_rate"]),
                    source_duration=float(source["duration_seconds"]),
                    fragment_count=len(fragments), duration_stats=duration_stats,
                    track=track, render_file=relative_audio,
                ))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            message = str(exc)
            source_record.update({
                "status": "failed", "error": message,
                "output_dir": source_output.relative_to(destination).as_posix(),
            })
            csv_rows.append(_track_row(
                family=item.family, variant=item.variant, source=item.relative_path,
                fingerprint="", source_rate=0, source_duration=0.0,
                fragment_count=0, duration_stats=_duration_statistics([]),
                error=message,
            ))
        source_records.append(source_record)

    family_summary: dict[str, Any] = {}
    for family in sorted({item.family for item in selected}, key=str.casefold):
        family_summary[family] = _aggregate_family_rows(
            family, [item for item in source_records if item["family"] == family],
            csv_rows,
        )

    manifest = {
        "format": "eli_lab_reawarp_break_family_matrix",
        "version": MATRIX_VERSION,
        "collection": "samples/Breaks",
        "selection": selection,
        "analysis_and_matching_settings": settings,
        "method": {
            "analysis": "same transient threshold, minimum interval and fragment cap for every source",
            "level_matching": (
                "active-frame RMS; each transformation is matched to its own source reference "
                "with the same gate, sample-peak ceiling and makeup-gain cap"
            ),
            "cross_source_level_policy": (
                "source recordings are not normalised against one another; their original "
                "relative level differences remain visible"
            ),
            "selection": "evenly spaced numbered variants per family; per_family=None includes every recording",
        },
        "family_summary": family_summary,
        "sources": source_records,
        "rows": csv_rows,
        "note": (
            "No perceptual ranking is inferred. Use the technical measurements and the "
            "per-source listening sets to decide what transition or reassembly experiments "
            "deserve another listening pass."
        ),
    }
    manifest_path = destination / "matrix.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False,
                   allow_nan=False) + "\n",
        encoding="utf-8",
    )
    with (destination / "matrix.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as handle:
        writer = csv.DictWriter(
            handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(csv_rows)
    summary_path = destination / "family_summary.json"
    summary_path.write_text(
        json.dumps(family_summary, indent=2,
                   ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    report_path = destination / "index.html"
    _write_matrix_html(
        report_path, settings=settings, selection=selection,
        sources=source_records, family_summary=family_summary,
    )
    rendered_count = sum(
        item["status"] == "rendered" for item in source_records)
    return {
        "output_dir": destination, "manifest_path": manifest_path,
        "csv_path": destination / "matrix.csv",
        "family_summary_path": summary_path, "report_path": report_path,
        "selected_count": len(selected), "rendered_count": rendered_count,
        "failed_count": len(selected) - rendered_count, "sources": source_records,
        "family_summary": family_summary,
    }
