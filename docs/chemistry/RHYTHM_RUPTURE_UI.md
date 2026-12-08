# CHEM-02 / CHEM-03 — Rhythm & Rupture UI

**Workspace:** COMPOSE → Rhythm & Rupture  
**Implementation:** `src/reawarp/ui/pages/rhythm_rupture.py`  
**Research APIs:** `rhythm_research.py` and `rupture_research.py`

## Polymetric Phase Weave

The layer table exposes voice, rational cycle length, steps per cycle, Euclidean pulse count, initial phase, per-cycle phase drift, dropout probability, ghost probability and maximum ghosts per cycle. The workspace also exposes the root seed, audition tempo, phrase length and event budget.

The comparison is intentionally paired:

- **Before / static cycles:** same layer definitions and root seed, with phase drift, dropout and ghosts disabled.
- **After / phase weave:** the exact edited layer definitions, including their phase drift, omissions and bounded ghost events.

The original algorithm's exact rational beat positions and per-layer diagnostics are retained. Kick anchors are derived from active Euclidean steps and protected.

## Rupture Grammar

The profile selector exposes four existing gestures:

| Profile | Existing symbolic behaviour |
|---|---|
| `shatter` | Asymmetric burst and a removed middle/late region |
| `burst_gap` | Burst followed by an explicit silence window |
| `stutter_return` | Uneven ratchet with a velocity contour, then a gap |
| `collapse` | Progressive omission while retaining protected anchors and each voice's final residue |

The root seed, beat window, generated-event budget and optional additional protected event IDs are editable. The source selector offers the deterministic reference groove, the latest generated phase weave, or the current project Score when a project is loaded.

The page sends a detached event sequence to `compose_rhythmic_rupture`. The recipe's protected, omitted, preserved and derived event IDs, expansions, rationale and deliberate silence windows are shown. Loading a project supplies a read-only Score source; no transformation is committed to the project.

## Before/after audition

Both versions are rendered through the existing `ScoreRenderer` at the same sample rate and tempo map for the selected beat window. A single shared peak-safety gain is applied to the pair; the versions are not individually normalized, so changes in event activity remain audible. The existing waveform/spectrogram widget and shared audio player are reused.

The renderer's deterministic reference voice is used for this research audition. It is intended to compare algorithmic timing and structure, not to replace a final production render through project sample banks and production synthesis voices.

## Determinism and limits

- Same algorithm version, parameters, source events and seed reproduce the same generated events and preview audio.
- Phase-weave timing remains rational in beats.
- Rupture recipes remain bound to the original source event fingerprint and retain their lineage IDs.
- Event/cycle/expansion budgets are validated by the existing research APIs.
- The UI does not create a second event model, renderer, candidate service or project format.
- Listening judgement remains human. Event count, alignment period and diagnostics are descriptive, not automatic quality scores.

## Verification

The chemistry workflow compiles the workspace and runs offscreen Qt smoke tests alongside the existing rhythm, rupture and source-break research suite.
