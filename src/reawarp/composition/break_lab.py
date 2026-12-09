"""Reproducible source-break listening lab with level-matched WAV exports."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from reawarp.composition.break_genealogy import (
    analyze_break_genealogy,
    compose_fragment_reassembly,
)
from reawarp.core.random_streams import derive_seed
from reawarp.export.wav import read_wav, write_wav

LISTENING_LAB_VERSION = 2
LISTENING_SEED_VERSION = 1
LISTENING_MODES = ("cutup", "fracture", "stutter_return", "reverse_call")
HANDOFF_MODE = "cutup_crossfade"


@dataclass(frozen=True, slots=True)
class LevelMetrics:
    active_rms_dbfs: float
    peak_dbfs: float
    crest_factor_db: float
    active_frames: int


def _audio_2d(audio: np.ndarray) -> np.ndarray:
    samples = np.asarray(audio, dtype=np.float32)
    if samples.ndim == 1:
        samples = samples[:, None]
    if samples.ndim != 2 or samples.shape[1] not in (1, 2):
        raise ValueError("audio must be mono or stereo frame-major data")
    return np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0)


def _dbfs(value: float) -> float:
    return 20.0 * math.log10(max(float(value), 1e-12))


def measure_level(audio: np.ndarray, *, gate_db: float = -48.0) -> LevelMetrics:
    """Measure active-frame RMS and sample peak, excluding near-silence.

    Active RMS is used instead of whole-file RMS so intentional negative-space
    gaps do not cause the remaining break fragments to be boosted.
    """
    if not math.isfinite(float(gate_db)) or not -90.0 <= gate_db <= -12.0:
        raise ValueError("gate_db must be between -90 and -12 dBFS")
    samples = _audio_2d(audio)
    if samples.size == 0:
        return LevelMetrics(-240.0, -240.0, 0.0, 0)
    frame_rms = np.sqrt(
        np.mean(samples.astype(np.float64) ** 2, axis=1) + 1e-24
    )
    peak = float(np.max(np.abs(samples)))
    if peak <= 1e-12:
        return LevelMetrics(-240.0, _dbfs(peak), 0.0, 0)
    frame_peak = float(np.max(frame_rms))
    gate = max(1e-8, frame_peak * (10.0 ** (gate_db / 20.0)))
    active_mask = frame_rms >= gate
    if not np.any(active_mask):
        return LevelMetrics(-240.0, _dbfs(peak), 0.0, 0)
    active = samples[active_mask].astype(np.float64)
    active_rms = float(np.sqrt(np.mean(active * active) + 1e-24))
    active_db = _dbfs(active_rms)
    peak_db = _dbfs(peak)
    return LevelMetrics(
        active_rms_dbfs=active_db,
        peak_dbfs=peak_db,
        crest_factor_db=peak_db - active_db,
        active_frames=int(np.count_nonzero(active_mask)),
    )


def _level_match(
    source: np.ndarray,
    variants: dict[str, np.ndarray],
    *,
    peak_ceiling_dbfs: float,
    max_makeup_gain_db: float,
    gate_db: float,
) -> tuple[np.ndarray, dict[str, np.ndarray], dict[str, dict[str, Any]]]:
    if not math.isfinite(float(peak_ceiling_dbfs)) or not -12.0 <= peak_ceiling_dbfs <= 0.0:
        raise ValueError("peak_ceiling_dbfs must be between -12 and 0 dBFS")
    if (
        not math.isfinite(float(max_makeup_gain_db))
        or not 0.0 <= max_makeup_gain_db <= 24.0
    ):
        raise ValueError("max_makeup_gain_db must be between 0 and 24 dB")

    source = _audio_2d(source)
    source_metrics = measure_level(source, gate_db=gate_db)
    if source_metrics.active_frames == 0:
        raise ValueError(
            "source audio is silent; active-RMS matching is impossible")

    ceiling = 10.0 ** (peak_ceiling_dbfs / 20.0)
    source_peak = float(np.max(np.abs(source)))
    common_gain = min(1.0, ceiling / max(source_peak, 1e-12))
    reference = source * np.float32(common_gain)
    reference_metrics = measure_level(reference, gate_db=gate_db)
    target_rms = 10.0 ** (reference_metrics.active_rms_dbfs / 20.0)
    target_db = reference_metrics.active_rms_dbfs
    max_gain = 10.0 ** (max_makeup_gain_db / 20.0)

    matched: dict[str, np.ndarray] = {}
    reports: dict[str, dict[str, Any]] = {
        "source_reference": {
            "gain_db": _dbfs(common_gain),
            "active_rms_before_dbfs": source_metrics.active_rms_dbfs,
            "active_rms_dbfs": reference_metrics.active_rms_dbfs,
            "peak_dbfs": reference_metrics.peak_dbfs,
            "crest_factor_db": reference_metrics.crest_factor_db,
            "level_delta_db": 0.0,
            "peak_limited": source_peak * common_gain >= ceiling * 0.999999,
            "makeup_limited": False,
            "match_status": "reference",
            "active_frames": reference_metrics.active_frames,
        },
    }

    for name, audio in variants.items():
        samples = _audio_2d(audio)
        metrics = measure_level(samples, gate_db=gate_db)
        if metrics.active_frames == 0:
            raise ValueError(
                f"{name} render is silent; cannot match active RMS")
        variant_rms = 10.0 ** (metrics.active_rms_dbfs / 20.0)
        required_gain = target_rms / variant_rms
        peak = float(np.max(np.abs(samples)))
        peak_safe_gain = ceiling / max(peak, 1e-12)
        selected_gain = min(required_gain, max_gain, peak_safe_gain)
        peak_limited = peak_safe_gain < min(required_gain, max_gain) - 1e-9
        makeup_limited = max_gain < min(required_gain, peak_safe_gain) - 1e-9
        rendered = samples * np.float32(selected_gain)
        final_metrics = measure_level(rendered, gate_db=gate_db)
        delta = final_metrics.active_rms_dbfs - target_db
        status = "matched" if abs(delta) <= 0.5 else "peak-limited"
        if makeup_limited and abs(delta) > 0.5:
            status = "makeup-limited"
        matched[name] = rendered
        reports[name] = {
            "gain_db": _dbfs(selected_gain),
            "active_rms_before_dbfs": metrics.active_rms_dbfs,
            "active_rms_dbfs": final_metrics.active_rms_dbfs,
            "peak_dbfs": final_metrics.peak_dbfs,
            "crest_factor_db": final_metrics.crest_factor_db,
            "level_delta_db": delta,
            "peak_limited": bool(peak_limited),
            "makeup_limited": bool(makeup_limited),
            "match_status": status,
            "active_frames": final_metrics.active_frames,
        }
    return reference.astype(np.float32), matched, reports


def _waveform_envelope(audio: np.ndarray, bins: int = 1400) -> list[list[float]]:
    mono = _audio_2d(audio).mean(axis=1, dtype=np.float32)
    if len(mono) == 0:
        return []
    width = min(bins, len(mono))
    edges = np.linspace(0, len(mono), width + 1, dtype=np.int64)
    result: list[list[float]] = []
    for start, end in zip(edges[:-1], edges[1:]):
        segment = mono[int(start):max(int(start) + 1, int(end))]
        result.append(
            [float(np.min(segment)), float(np.max(segment))]
            if len(segment)
            else [0.0, 0.0]
        )
    return result


def _safe_json(data: Any) -> str:
    return (
        json.dumps(data, ensure_ascii=False,
                   separators=(",", ":"), allow_nan=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def _build_report_html(payload: dict[str, Any]) -> str:
    data = _safe_json(payload)
    template = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>REAWARP — Source Break Listening Lab</title>
<style>
:root{color-scheme:dark;--bg:#101114;--panel:#191b20;--panel2:#20232a;--line:#343842;--ink:#eceef2;--muted:#a0a6b2;--accent:#c8f36a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.55 Inter,ui-sans-serif,system-ui,sans-serif}
main{max-width:1120px;margin:0 auto;padding:32px 22px 64px}h1,h2,h3,p{margin-top:0}h1{font-size:clamp(24px,4vw,38px);letter-spacing:-.04em;margin-bottom:4px}h2{font-size:19px;letter-spacing:-.02em;margin-bottom:12px}h3{font-size:15px;margin-bottom:5px}.eyebrow{color:var(--accent);font-size:11px;letter-spacing:.16em;text-transform:uppercase;font-weight:700}.subtle,.muted{color:var(--muted)}.hero{padding-bottom:25px;border-bottom:1px solid var(--line);margin-bottom:24px}
.meta{display:flex;flex-wrap:wrap;gap:8px 20px;color:var(--muted);font-size:12px;margin-top:16px}.meta strong{color:var(--ink);font-weight:600}
.section{margin:28px 0}.panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px;margin:12px 0}.source-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.track{min-width:0}.track-head{display:flex;justify-content:space-between;gap:8px;align-items:flex-start}.track-title{font-weight:700}.track-meta{font-size:11px;color:var(--muted);text-align:right}.wave{display:block;width:100%;height:112px;background:#0e1013;border:1px solid #30343c;border-radius:7px;margin:11px 0 8px}
audio{width:100%;height:34px}.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}.chip{border:1px solid var(--line);border-radius:5px;padding:3px 7px;font-size:10px;color:var(--muted)}
.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;margin-top:10px}.metric{background:var(--panel2);border-radius:6px;padding:7px}.metric b{display:block;font-size:13px;font-variant-numeric:tabular-nums}.metric span{display:block;color:var(--muted);font-size:10px}
.legend{font-size:11px;color:var(--muted);display:flex;flex-wrap:wrap;gap:8px}.dot{width:8px;height:8px;border-radius:2px;display:inline-block;margin-right:4px}
table{width:100%;border-collapse:collapse;font-size:12px}th,td{text-align:left;padding:8px;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--muted);font-weight:600}td code{font-size:10px;color:var(--accent);overflow-wrap:anywhere}
.score-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.ab-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.ab-grid label{display:grid;gap:6px;color:var(--muted);font-size:12px}.ab-progress{display:grid;grid-template-columns:1fr;gap:6px;margin-top:10px}.ab-progress input{width:100%;accent-color:var(--accent)}.loop-toggle{display:inline-flex;align-items:center;gap:7px;color:var(--muted);font-size:12px}.loop-toggle input{accent-color:var(--accent)}.chip-button{cursor:pointer;background:var(--panel2);color:var(--ink);font:inherit;text-align:left}.chip-button:hover{border-color:var(--accent);color:var(--accent)}
.score-card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px}.score-row{display:grid;grid-template-columns:1fr 100px;gap:10px;align-items:center;margin:9px 0}.score-row label{font-size:12px;color:var(--muted)}select,textarea,button{background:var(--panel2);border:1px solid var(--line);color:var(--ink);border-radius:7px;font:inherit;padding:8px}select{width:100%}textarea{width:100%;min-height:76px;resize:vertical}button{cursor:pointer;background:var(--accent);color:#171a12;border-color:var(--accent);font-weight:700;padding:10px 14px}button.secondary{background:var(--panel2);color:var(--ink);border-color:var(--line)}.actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:16px}.footnote{font-size:11px;color:var(--muted);max-width:850px}
@media(max-width:720px){main{padding:22px 14px 40px}.source-grid,.score-grid,.ab-grid{grid-template-columns:1fr}.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.panel{padding:12px}th:nth-child(2),td:nth-child(2){display:none}.wave{height:96px}}
</style>
</head>
<body>
<main>
<header class="hero">
<div class="eyebrow">ELI LAB · REAWARP / 再変形 · CHEM-03</div>
<h1>Source Break Listening Lab</h1>
<p class="subtle">One source break. Six level-matched listens. Trace every fragment and handoff back to its original frames, then record what actually works.</p>
<div class="meta" id="lab-meta"></div>
</header>
<section class="section">
<h2>01 / Listening set</h2>
<p class="footnote">All files are exported at the source sample rate. Active-RMS matching excludes near-silent frames so deliberate gaps do not trigger compensating gain. A peak ceiling and makeup-gain cap prevent unsafe boosts; any unmatched render is marked below. The source reference keeps its original timing and order, with only a common playback gain applied for headroom.</p>
<div class="source-grid" id="tracks"></div>
</section>
<section class="section">
<h2>02 / Focused A/B fragment audition</h2>
<p class="footnote">Choose one transformation and one placement. A plays the untouched source fragment; B plays the corresponding reassembled placement. Use Switch A/B to alternate at the same relative point, or loop the selected region while listening.</p>
<div class="panel">
<div class="ab-grid">
<label>Transformation<select id="ab-variant"></select></label>
<label>Fragment / placement<select id="ab-fragment"></select></label>
</div>
<div class="actions">
<button id="ab-play-a">Play A · source</button>
<button id="ab-play-b">Play B · reassembled</button>
<button class="secondary" id="ab-switch">Switch A / B</button>
<button class="secondary" id="ab-pause">Pause</button>
<label class="loop-toggle"><input type="checkbox" id="ab-loop"> Loop selected region</label>
</div>
<div class="ab-progress">
<input type="range" id="ab-position" min="0" max="1000" value="0" aria-label="Audition position">
<span id="ab-status" class="footnote" aria-live="polite">Ready · choose a placement or compare the full phrase</span>
</div>
<audio id="ab-player" preload="none" hidden></audio>
</div>
</section>
<section class="section">
<h2>03 / Source fragment map</h2>
<p class="footnote">Detected boundaries are measured in source frames. Colored regions identify fragment IDs; output lanes show the fragment's new placement and its source interval. Silence is left blank.</p>
<div class="panel">
<canvas class="wave" id="source-map" aria-label="Detected source fragment boundaries"></canvas>
<div class="legend" id="fragment-legend"></div>
</div>
<div class="panel" style="overflow-x:auto">
<table><thead><tr><th>Fragment</th><th>Source frames</th><th>Duration</th><th>Parent / split</th><th>RMS</th><th>Crest</th></tr></thead><tbody id="fragment-table"></tbody></table>
</div>
<div id="lineage-maps"></div>
</section>
<section class="section">
<h2>04 / Listening evaluation</h2>
<p class="footnote">Rate the musical result, not its event count. Use 1 = weak / unclear and 5 = compelling / clear. The scores are a personal listening record, not an automatic quality model.</p>
<div class="score-grid" id="scorecards"></div>
<div class="actions">
<button id="export-evaluation">Export listening notes (.json)</button>
<button class="secondary" id="clear-evaluation">Clear ratings</button>
<span id="evaluation-status" class="footnote" aria-live="polite"></span>
</div>
</section>
<section class="section">
<h2>05 / Experiment record</h2>
<p class="footnote">The companion manifest contains exact recipes, seeds, frame ranges, level-match details and source fingerprint. Use it to reproduce or discuss a listening result.</p>
<p><a href="manifest.json" style="color:var(--accent)">Open manifest.json</a></p>
</section>
</main>
<script>
const LAB = __LAB_DATA__;
const COLORS = ["#c8f36a","#77c7ff","#ffb86b","#d9a0ff","#ff7f91","#7de0c3","#e5d36f","#9ba8ff","#f4a6e6","#a9d77c"];
const $ = function(id){return document.getElementById(id);};
const metaPairs = [
  ["Source",LAB.source.filename],["Sample rate",LAB.source.sample_rate.toLocaleString()+" Hz"],
  ["Duration",(LAB.source.frame_count/LAB.source.sample_rate).toFixed(3)+" s"],
  ["Fragments",String(LAB.fragments.length)],["Seed",String(LAB.seed)],
  ["Fingerprint",LAB.source.fingerprint.slice(0,18)+"…"]
];
if (LAB.source.catalog) {
  const catalog = LAB.source.catalog;
  const variant = catalog.variant == null ? "" : " / " + String(catalog.variant).padStart(2,"0");
  metaPairs.splice(1,0,["Break family",String(catalog.family || "unknown") + variant]);
}
metaPairs.forEach(function(pair){const span=document.createElement("span"),strong=document.createElement("strong");span.append(document.createTextNode(pair[0]+" "));strong.textContent=pair[1];span.append(strong);$("lab-meta").append(span);});
function drawWave(canvas, track, showFragments) {
  const rect=canvas.getBoundingClientRect(),dpr=window.devicePixelRatio||1;
  const w=Math.max(1,Math.round(rect.width*dpr)),h=Math.max(1,Math.round(rect.height*dpr));
  canvas.width=w;canvas.height=h;
  const ctx=canvas.getContext("2d");ctx.scale(dpr,dpr);
  const cw=rect.width,ch=rect.height,mid=ch/2,frameCount=track.frame_count,spans=track.segments||[];
  ctx.fillStyle="#0e1013";ctx.fillRect(0,0,cw,ch);
  spans.forEach(function(s){const x=s.output_start_frame/frameCount*cw,x2=s.output_end_frame/frameCount*cw;ctx.fillStyle=COLORS[s.color_index%COLORS.length]+"18";ctx.fillRect(x,0,Math.max(1,x2-x),ch);});
  (track.transitions||[]).forEach(function(t){const x=t.start_frame/frameCount*cw,x2=t.end_frame/frameCount*cw;ctx.fillStyle="#77c7ff24";ctx.fillRect(x,0,Math.max(1,x2-x),ch);ctx.strokeStyle="#77c7ff";ctx.lineWidth=1;ctx.strokeRect(x,1,Math.max(1,x2-x),ch-2);});
  ctx.strokeStyle="#7a8290";ctx.globalAlpha=.65;ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(0,mid);ctx.lineTo(cw,mid);ctx.stroke();ctx.globalAlpha=1;
  ctx.lineWidth=1;ctx.strokeStyle="#e6eaf0";ctx.beginPath();
  track.waveform.forEach(function(p,i){const x=i/(track.waveform.length-1||1)*cw;ctx.moveTo(x,mid-p[1]*mid*.92);ctx.lineTo(x,mid-p[0]*mid*.92);});ctx.stroke();
  if(showFragments){spans.forEach(function(s){const x=s.output_start_frame/frameCount*cw;ctx.strokeStyle=COLORS[s.color_index%COLORS.length];ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,ch);ctx.stroke();});}
}
function createTrack(track,trackIndex) {
  const card=document.createElement("article");card.className="panel track";
  const head=document.createElement("div");head.className="track-head";
  const title=document.createElement("div");
  const trackTitle=document.createElement("div");trackTitle.className="track-title";trackTitle.textContent=track.label;
  const trackDescription=document.createElement("div");trackDescription.className="muted";trackDescription.style.fontSize="11px";trackDescription.textContent=track.description;
  title.append(trackTitle,trackDescription);
  const meta=document.createElement("div");meta.className="track-meta";meta.textContent=track.duration_seconds.toFixed(3)+" s";
  head.append(title,meta);card.append(head);
  const canvas=document.createElement("canvas");canvas.className="wave";canvas.dataset.trackIndex=String(trackIndex);canvas.setAttribute("aria-label",track.label+" waveform and fragment placements");card.append(canvas);
  const audio=document.createElement("audio");audio.controls=true;audio.preload="none";audio.src=track.filename;card.append(audio);
  const stats=document.createElement("div");stats.className="metrics";
  [
    ["Active RMS",track.level.active_rms_dbfs.toFixed(1)+" dBFS"],
    ["Peak",track.level.peak_dbfs.toFixed(1)+" dBFS"],
    ["Gain",track.level.gain_db.toFixed(2)+" dB"],
    ["Level Δ",track.level.level_delta_db.toFixed(2)+" dB"]
  ].forEach(function(pair){const metric=document.createElement("div");metric.className="metric";const value=document.createElement("b");value.textContent=pair[1];const label=document.createElement("span");label.textContent=pair[0];metric.append(value,label);stats.append(metric);});
  card.append(stats);
  const note=document.createElement("div");note.className="chips";
  const tag=document.createElement("span");tag.className="chip";tag.textContent=track.level.match_status+(track.level.peak_limited?" · peak ceiling":"");note.append(tag);
  if(track.gaps.length){const gap=document.createElement("span");gap.className="chip";gap.textContent=track.gaps.length+" intentional gap(s)";note.append(gap);}
  if(track.transitions&&track.transitions.length){const handoff=document.createElement("span");handoff.className="chip";const overlap=track.transitions.reduce(function(total,item){return total+item.duration_frames;},0)/track.sample_rate*1000;handoff.textContent=track.transitions.length+" Equal-power handoffs · "+overlap.toFixed(1)+" ms total";note.append(handoff);}
  card.append(note);$("tracks").append(card);drawWave(canvas,track,track.mode==="source_reference");
}
LAB.tracks.forEach(function(track,index){createTrack(track,index);});
const sourceTrack=LAB.tracks[0];
const abPlayer=$("ab-player");
const nativePlayers=Array.from(document.querySelectorAll("#tracks audio"));
let abRegion={side:"A",start:0,end:sourceTrack.frame_count,track:sourceTrack};
let abCurrentSide="A";
let abRequestToken=0;
const abVariant=$("ab-variant"),abFragment=$("ab-fragment"),abPosition=$("ab-position");
LAB.tracks.slice(1).forEach(function(track){abVariant.append(new Option(track.label,track.mode));});
function selectedVariant(){return LAB.tracks.find(function(track){return track.mode===abVariant.value;})||LAB.tracks[1];}
function populateABFragments(){
  const track=selectedVariant();
  abFragment.replaceChildren();
  abFragment.append(new Option("Full phrase","full"));
  track.segments.forEach(function(segment,index){
    const occurrence=track.segments.slice(0,index+1).filter(function(item){return item.fragment_id===segment.fragment_id;}).length;
    const extra=occurrence>1?" · copy "+occurrence:"";
    abFragment.append(new Option(segment.short_id+" · "+(segment.gesture||"source")+extra,String(index)));
  });
  abFragment.value="full";
}
function resolveABRegion(side){
  const track=selectedVariant();
  const value=abFragment.value;
  if(value==="full"){
    const selected=side==="A"?sourceTrack:track;
    return {track:selected,start:0,end:selected.frame_count,label:side==="A"?"source phrase":track.mode+" phrase"};
  }
  const segment=track.segments[Number(value)];
  if(!segment) return resolveABRegion("A");
  if(side==="A"){
    return {track:sourceTrack,start:segment.source_start_frame,end:segment.source_end_frame,label:segment.short_id+" source fragment"};
  }
  return {track:track,start:segment.output_start_frame,end:segment.output_end_frame,label:segment.short_id+" reassembled placement"};
}
function stopNativePlayers(){
  nativePlayers.forEach(function(player){player.pause();});
}
function updateABProgress(){
  const length=abRegion.end-abRegion.start;
  if(length<=0) return;
  if(abPlayer.currentTime>=abRegion.end/abRegion.track.sample_rate){
    if($("ab-loop").checked){
      abPlayer.currentTime=abRegion.start/abRegion.track.sample_rate;
    }else{
      abPlayer.pause();
      abPosition.value="1000";
      return;
    }
  }
  const current=abPlayer.currentTime*abRegion.track.sample_rate;
  const fraction=Math.max(0,Math.min(1,(current-abRegion.start)/length));
  abPosition.value=String(Math.round(fraction*1000));
}
function playABSide(side,normalizedPosition){
  const region=resolveABRegion(side);
  if(region.end<=region.start) return;
  stopNativePlayers();
  const requestToken=++abRequestToken;
  abPlayer.pause();
  abRegion=region;
  abCurrentSide=side;
  const requestedPosition=Math.max(0,Math.min(1,Number(normalizedPosition)||0));
  const startSeconds=region.start/region.track.sample_rate;
  const endSeconds=region.end/region.track.sample_rate;
  const onReady=function(){
    abPlayer.removeEventListener("loadedmetadata",onReady);
    if(requestToken!==abRequestToken) return;
    abPlayer.currentTime=startSeconds+(endSeconds-startSeconds)*requestedPosition;
    abPosition.value=String(Math.round(requestedPosition*1000));
    $("ab-status").textContent=(side==="A"?"A · source · ":"B · reassembled · ")+region.label;
    abPlayer.play().then(function(){
      if(requestToken===abRequestToken) $("ab-status").textContent=(side==="A"?"Playing A · ":"Playing B · ")+region.label;
    }).catch(function(error){
      if(requestToken===abRequestToken) $("ab-status").textContent="Playback could not start: "+error.message;
    });
  };
  abPlayer.src=region.track.filename;
  abPlayer.load();
  if(abPlayer.readyState>=1) onReady();
  else abPlayer.addEventListener("loadedmetadata",onReady,{once:true});
}
abVariant.addEventListener("change",populateABFragments);
populateABFragments();
$("ab-play-a").addEventListener("click",function(){playABSide("A",0);});
$("ab-play-b").addEventListener("click",function(){playABSide("B",0);});
$("ab-switch").addEventListener("click",function(){
  const progress=Number(abPosition.value)/1000;
  playABSide(abCurrentSide==="A"?"B":"A",progress);
});
$("ab-pause").addEventListener("click",function(){abRequestToken+=1;abPlayer.pause();$("ab-status").textContent="Paused · "+(abCurrentSide==="A"?"A source":"B reassembled");});
abPosition.addEventListener("input",function(){
  if(abRegion.end<=abRegion.start||abPlayer.readyState<1) return;
  const fraction=Number(abPosition.value)/1000;
  abPlayer.currentTime=(abRegion.start+(abRegion.end-abRegion.start)*fraction)/abRegion.track.sample_rate;
});
abPlayer.addEventListener("timeupdate",updateABProgress);
abPlayer.addEventListener("play",stopNativePlayers);
nativePlayers.forEach(function(player){player.addEventListener("play",function(){abRequestToken+=1;abPlayer.pause();nativePlayers.forEach(function(other){if(other!==player) other.pause();});});});
$("source-map").dataset.trackIndex="0";$("source-map").dataset.fragments="true";drawWave($("source-map"),sourceTrack,true);
LAB.fragments.forEach(function(f,i){const span=document.createElement("span"),dot=document.createElement("i");dot.className="dot";dot.style.background=COLORS[i%COLORS.length];span.append(dot,document.createTextNode(f.short_id));$("fragment-legend").append(span);});

LAB.fragments.forEach(function(f){const row=document.createElement("tr");[f.short_id,f.source_start_frame.toLocaleString()+"–"+f.source_end_frame.toLocaleString(),f.duration_ms.toFixed(1)+" ms",(f.depth>1?"child · ":"")+f.split_method,f.rms.toFixed(3),f.crest_factor.toFixed(2)].forEach(function(value,index){const cell=document.createElement("td");if(index===0){const code=document.createElement("code");code.textContent=value;cell.append(code);}else{cell.textContent=value;}row.append(cell);});$("fragment-table").append(row);});

const lineageRoot=$("lineage-maps");
LAB.tracks.slice(1).forEach(function(track){
  const panel=document.createElement("div");panel.className="panel";
  const heading=document.createElement("h3");heading.textContent=track.label+" · output-to-source lineage";panel.append(heading);
  const canvas=document.createElement("canvas");canvas.className="wave";canvas.dataset.trackIndex=String(LAB.tracks.indexOf(track));panel.append(canvas);lineageRoot.append(panel);drawWave(canvas,track,false);
  const rows=document.createElement("div");rows.style.cssText="display:flex;flex-wrap:wrap;gap:5px";
  track.segments.forEach(function(s){
    const chip=document.createElement("button");chip.type="button";chip.className="chip chip-button";chip.style.borderLeft="3px solid "+COLORS[s.color_index%COLORS.length];
    chip.textContent=s.short_id+": src "+s.source_start_frame+"–"+s.source_end_frame+" → out "+s.output_start_frame+"–"+s.output_end_frame+(s.reverse?" · reverse":"")+" · audition";
    chip.addEventListener("click",function(){
      abVariant.value=track.mode;populateABFragments();abFragment.value=String(track.segments.indexOf(s));playABSide("B",0);
      $("ab-play-a").focus();
    });
    rows.append(chip);
  });
  panel.append(rows);
  if(track.gaps.length){const gap=document.createElement("p");gap.className="footnote";gap.textContent="Intentional gaps (output frames): "+track.gaps.map(function(g){return g[0]+"–"+g[1];}).join(", ");panel.append(gap);}
});
const criteria=[
 ["source_identity","Source identity","Does the result remain recognisably related to the original break?"],
 ["rupture_intent","Rupture intention","Does the disruption feel composed rather than arbitrary?"],
 ["rhythmic_character","Rhythmic character","Does it create a distinctive rhythmic phrase or breakcore gesture?"],
 ["negative_space","Negative space","Do gaps and returns contribute to the groove?"],
 ["overall_compelling","Overall compellingness","Would you keep or develop this transformation?"]
];
const scoreState={};
LAB.tracks.slice(1).forEach(function(track){
  scoreState[track.mode]={};
  const card=document.createElement("article");card.className="score-card";
  const heading=document.createElement("h3");heading.textContent=track.label;card.append(heading);
  const desc=document.createElement("p");desc.className="footnote";desc.textContent=track.description;card.append(desc);
  criteria.forEach(function(item){
    const key=item[0],label=item[1],help=item[2];
    const row=document.createElement("div");row.className="score-row";
    const l=document.createElement("label");l.textContent=label;l.title=help;
    const s=document.createElement("select");s.dataset.mode=track.mode;s.dataset.key=key;
    s.append(new Option("—",""));[1,2,3,4,5].forEach(function(n){s.append(new Option(String(n),String(n)));});

    s.addEventListener("change",function(){scoreState[track.mode][key]=s.value===""?null:Number(s.value);});
    row.append(l,s);card.append(row);
  });
  const noteLabel=document.createElement("label");noteLabel.className="muted";noteLabel.textContent="Listening notes";
  const note=document.createElement("textarea");note.dataset.mode=track.mode;note.placeholder="What did you hear? What should be retained, changed or rejected?";
  note.addEventListener("input",function(){scoreState[track.mode].notes=note.value;});
  card.append(noteLabel,note);$("scorecards").append(card);
});
$("export-evaluation").addEventListener("click",function(){
  const evaluation={format:"eli_lab_reawarp_listening_evaluation",version:1,source_fingerprint:LAB.source.fingerprint,seed:LAB.seed,created_at:new Date().toISOString(),rating_scale:"1 = weak / unclear; 5 = compelling / clear",results:scoreState};
  const blob=new Blob([JSON.stringify(evaluation,null,2)],{type:"application/json"});
  const url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="listening_evaluation.json";a.click();URL.revokeObjectURL(url);
  $("evaluation-status").textContent="Evaluation JSON exported.";
});
$("clear-evaluation").addEventListener("click",function(){
  document.querySelectorAll("#scorecards select").forEach(function(s){s.value="";});
  document.querySelectorAll("#scorecards textarea").forEach(function(t){t.value="";});
  Object.keys(scoreState).forEach(function(k){scoreState[k]={};});
  $("evaluation-status").textContent="Ratings cleared.";
});
window.addEventListener("resize",function(){
  document.querySelectorAll("canvas.wave").forEach(function(canvas){
    const trackIndex=Number(canvas.dataset.trackIndex||0);
    drawWave(canvas,LAB.tracks[trackIndex]||sourceTrack,canvas.dataset.fragments==="true");
  });
});
</script>
</body></html>"""
    return template.replace("__LAB_DATA__", data)


def run_source_break_listening_lab(
    input_path: str | Path,
    output_dir: str | Path,
    *,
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
    source_catalog: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Render a source reference, four gestures and one isolated handoff comparison."""
    source_path = Path(input_path).expanduser().resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f"source break does not exist: {source_path}")
    if source_path.suffix.lower() != ".wav":
        raise ValueError(
            "source-break lab currently accepts PCM WAV files only")
    if bit_depth not in (16, 24):
        raise ValueError("bit_depth must be 16 or 24")
    if (
        isinstance(handoff_crossfade_ms, bool)
        or not math.isfinite(float(handoff_crossfade_ms))
        or not 0.0 <= handoff_crossfade_ms <= 80.0
    ):
        raise ValueError(
            "handoff_crossfade_ms must be finite and between zero and 80")
    if isinstance(seed, bool) or not isinstance(seed, (int, str)):
        raise ValueError("seed must be an integer or string")
    if isinstance(seed, str) and not seed.strip():
        raise ValueError("seed cannot be empty")
    if source_catalog is not None:
        if not isinstance(source_catalog, dict):
            raise ValueError(
                "source_catalog must be a JSON-compatible dictionary")
        try:
            json.dumps(source_catalog, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "source_catalog must contain only JSON-safe values") from exc

    source_audio, sample_rate = read_wav(source_path)
    if measure_level(source_audio, gate_db=gate_db).active_frames == 0:
        raise ValueError(
            "source break is silent; cannot create a listening set")
    genealogy = analyze_break_genealogy(
        source_audio,
        sample_rate,
        threshold=threshold,
        min_interval_ms=min_interval_ms,
        max_fragments=max_fragments,
    )
    if len(genealogy.leaf_fragments) < 4:
        raise ValueError(
            f"transient analysis found only {len(genealogy.leaf_fragments)} fragments; "
            "the listening set needs at least four. Try lowering --threshold "
            "or --min-interval-ms, or choose a break with clearer attacks."
        )

    rendered = {}
    mode_seeds = {}
    for mode in LISTENING_MODES:
        mode_seed = derive_seed(
            seed, f"chem03:listening-lab:v{LISTENING_SEED_VERSION}:{mode}")
        mode_seeds[mode] = mode_seed
        rendered[mode] = compose_fragment_reassembly(
            genealogy,
            mode=mode,
            seed=mode_seed,
            gap_ms=gap_ms,
            stutter_repeats=stutter_repeats,
        )

    # Isolate the handoff treatment: exact cutup order and seed, with only
    # equal-power overlap envelopes added at adjacent non-gap boundaries.
    rendered[HANDOFF_MODE] = compose_fragment_reassembly(
        genealogy,
        mode="cutup",
        seed=mode_seeds["cutup"],
        crossfade_ms=handoff_crossfade_ms,
        crossfade_curve="equal_power",
    )
    track_modes = (*LISTENING_MODES, HANDOFF_MODE)

    reference_audio, matched_audio, level_reports = _level_match(
        source_audio,
        {mode: result.audio for mode, result in rendered.items()},
        peak_ceiling_dbfs=peak_ceiling_dbfs,
        max_makeup_gain_db=max_makeup_gain_db,
        gate_db=gate_db,
    )

    destination = Path(output_dir).expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    tracks: list[dict[str, Any]] = []

    reference_name = "source_reference.wav"
    write_wav(destination / reference_name,
              reference_audio, sample_rate, bit_depth)
    source_segments = []
    for index, fragment in enumerate(genealogy.leaf_fragments):
        source_segments.append(
            {
                "fragment_id": fragment.fragment_id,
                "short_id": f"F{index + 1:02d}",
                "source_start_frame": fragment.source_start_frame,
                "source_end_frame": fragment.source_end_frame,
                "output_start_frame": fragment.source_start_frame,
                "output_end_frame": fragment.source_end_frame,
                "color_index": index,
                "reverse": False,
            }
        )
    tracks.append(
        {
            "mode": "source_reference",
            "label": "00 · Source reference",
            "description": "Original timing and order · common playback gain only",
            "filename": reference_name,
            "frame_count": int(reference_audio.shape[0]),
            "duration_seconds": float(reference_audio.shape[0] / sample_rate),
            "sample_rate": sample_rate,
            "level": level_reports["source_reference"],
            "segments": source_segments,
            "gaps": [],
            "waveform": _waveform_envelope(reference_audio),
        }
    )

    fragment_index = {
        item.fragment_id: index
        for index, item in enumerate(genealogy.leaf_fragments)
    }
    for track_index, mode in enumerate(track_modes, start=1):
        result = rendered[mode]
        audio = matched_audio[mode]
        filename = f"{track_index:02d}_{mode}.wav"
        write_wav(destination / filename, audio, sample_rate, bit_depth)
        segments = [
            {
                "fragment_id": item.fragment_id,
                "short_id": f"F{fragment_index.get(item.fragment_id, -1) + 1:02d}",
                "source_start_frame": item.source_start_frame,
                "source_end_frame": item.source_end_frame,
                "output_start_frame": item.output_start_frame,
                "output_end_frame": item.output_end_frame,
                "color_index": max(0, fragment_index.get(item.fragment_id, 0)),
                "reverse": item.reverse,
                "gesture": item.gesture,
                "ancestry": list(item.ancestry),
            }
            for item in result.lineage
        ]
        description = {
            "cutup": "Internal fragments reordered · opening and ending anchors fixed",
            "fracture": "Two irregular clusters · deliberate gaps · source return",
            "stutter_return": "One transient fractured into uneven repeats · gap · source return",
            "reverse_call": "Source fragment followed by its reversed answer",
            HANDOFF_MODE: (
                f"Same cutup order and seed · equal-power handoffs · "
                f"{handoff_crossfade_ms:g} ms overlap"
            ),
        }[mode]
        label = (
            f"{track_index:02d} · Cutup · equal-power handoff "
            f"({handoff_crossfade_ms:g} ms)"
            if mode == HANDOFF_MODE
            else f"{track_index:02d} · {mode.replace('_', ' ').title()}"
        )
        tracks.append(
            {
                "mode": mode,
                "label": label,
                "description": description,
                "filename": filename,
                "frame_count": int(audio.shape[0]),
                "duration_seconds": float(audio.shape[0] / sample_rate),
                "sample_rate": sample_rate,
                "level": level_reports[mode],
                "segments": segments,
                "gaps": [list(item) for item in result.recipe.intentional_gaps],
                "transitions": [item.to_dict() for item in result.recipe.transitions],
                "recipe": result.recipe.to_dict(),
                "lineage": [item.to_dict() for item in result.lineage],
                "waveform": _waveform_envelope(audio),
            }
        )

    fragment_rows = []
    for index, item in enumerate(genealogy.leaf_fragments):
        fragment_rows.append(
            {
                **item.to_dict(),
                "short_id": f"F{index + 1:02d}",
                "duration_ms": item.duration_ms(sample_rate),
            }
        )

    manifest = {
        "format": "eli_lab_reawarp_source_break_listening_lab",
        "version": LISTENING_LAB_VERSION,
        "source": {
            "filename": source_path.name,
            "source_id": genealogy.source_id,
            "fingerprint": genealogy.source_fingerprint,
            "sample_rate": sample_rate,
            "frame_count": genealogy.frame_count,
            "channels": genealogy.channels,
            "duration_seconds": genealogy.frame_count / sample_rate,
            **({"catalog": dict(source_catalog)} if source_catalog else {}),
        },
        "seed": seed,
        "analysis": {
            "threshold": threshold,
            "min_interval_ms": min_interval_ms,
            "max_fragments": max_fragments,
            "detected_leaf_fragments": len(genealogy.leaf_fragments),
        },
        "level_matching": {
            "method": "active_frame_rms",
            "gate_db": gate_db,
            "peak_ceiling_dbfs": peak_ceiling_dbfs,
            "max_makeup_gain_db": max_makeup_gain_db,
            "target_active_rms_dbfs": level_reports["source_reference"]["active_rms_dbfs"],
            "note": (
                "Near-silent frames are excluded from the RMS target so deliberate "
                "gaps are not compensated with extra gain. A peak ceiling or makeup "
                "gain cap can prevent an exact match; see each track's match_status."
            ),
            "tracks": level_reports,
        },
        "genealogy": genealogy.manifest(),
        "fragments": fragment_rows,
        "tracks": [
            {key: value for key, value in track.items() if key != "waveform"}
            for track in tracks
        ],
    }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False,
                   allow_nan=False) + "\n",
        encoding="utf-8",
    )
    html_tracks = [
        {
            key: value
            for key, value in track.items()
            if key in {
                "mode", "label", "description", "filename", "frame_count",
                "duration_seconds", "sample_rate", "level", "segments", "gaps",
                "transitions", "waveform",
            }
        }
        for track in tracks
    ]
    report_payload = {
        "source": manifest["source"],
        "seed": seed,
        "fragments": fragment_rows,
        "tracks": html_tracks,
    }
    (destination / "index.html").write_text(
        _build_report_html(report_payload), encoding="utf-8"
    )
    return {
        "output_dir": destination,
        "manifest_path": destination / "manifest.json",
        "report_path": destination / "index.html",
        "tracks": tracks,
        "source_fingerprint": genealogy.source_fingerprint,
        "fragment_count": len(genealogy.leaf_fragments),
        "level_reports": level_reports,
    }
