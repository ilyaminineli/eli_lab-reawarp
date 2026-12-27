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

| Profile          | Existing symbolic behaviour                                                           |
| ---------------- | ------------------------------------------------------------------------------------- |
| `shatter`        | Asymmetric burst and a removed middle/late region                                     |
| `burst_gap`      | Burst followed by an explicit silence window                                          |
| `stutter_return` | Uneven ratchet with a velocity contour, then a gap                                    |
| `collapse`       | Progressive omission while retaining protected anchors and each voice's final residue |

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

## Materialising selected gestures into production

A production block below the two research tabs is an explicit bridge into the
existing M28 PhrasePlan and M33 arrangement editor. It lists editable, non-frozen
phrases from the current Score. Choose either Replace phrase content or Add as a
new rhythmic layer, then commit the selected static/weave version or the current
rupture result.

The import maps the experiment source window onto the target phrase using an
exact rational scale factor. Imported events receive deterministic Score event
IDs, preserve voice and event parameters, and carry source-event lineage. The
Score stores the algorithm ID/version, seed, serialisable recipe, source
fingerprint, source event snapshot where supplied, target/source windows, mapping
scale and imported event snapshot.

With an active M33 arrangement, the operation updates its matching arrangement
clip and is recorded as a normal undoable arrangement edit. Frozen clips remain
protected. Without M33, the same operation updates the existing M28 PhrasePlan
directly. Both paths commit to the canonical Score and request a production
render; audition alone never changes the project.
