# CHEM-03 — IDM / Breakcore Rupture Grammar

**Workstream:** chemistry  
**Status:** deterministic symbolic and source-audio research prototypes; not production M44 integration

## 1. Musical objective

CHEM-03 is not a request to make every break faster, denser or more random. It studies how a recognisable rhythmic phrase can be interrupted, fragmented, partially erased, momentarily over-articulated and then re-established.

A rupture is a relationship between **what the listener has learned**, **what is interrupted**, and **what returns**. An isolated burst without an established reference is only a cluster of events. A large dropout without a meaningful return is only a hole. The grammar therefore protects identity-bearing events and treats absence as a planned part of the phrase.

The research follows the IDM Composition Atlas:

- irregular bursts are separated by deliberate gaps;
- gaps are part of the motif, not empty leftover time;
- one stable anchor may orient a dense or unstable surface;
- an omission can become a recurring signature;
- ratchets are local gestures, not continuous density increases;
- repetition is retained when it strengthens recognition.

## 2. Symbolic phrase rupture

**Module:** `src/reawarp/composition/rupture_research.py`

The symbolic layer accepts an immutable sequence of `MusicalEvent` values and a rational beat window. It produces a serializable `RuptureRecipe`, then applies that recipe to produce a detached event sequence.

| Profile          | Gesture                                                                                               | Musical purpose                                                              |
| ---------------- | ----------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| `shatter`        | An early source event becomes an asymmetric burst; an unprotected middle-late region is removed       | Make a known phrase fracture, then leave a readable gap                      |
| `burst_gap`      | A short irregular burst is followed by an explicit silence window                                     | Make the burst act as a pickup into negative space                           |
| `stutter_return` | One source event becomes an uneven ratchet with a velocity contour; a short gap follows               | Create a local time fracture and let the established context reassert itself |
| `collapse`       | Non-anchor events are progressively omitted toward the end; the final event in each voice is retained | Make the groove lose parts of itself while leaving a residue                 |

These are four distinct behaviours, not four density settings. Bursts and ratchets use separate interval vocabularies and velocity contours. Generated events preserve the parent event's voice, pitch/frequency, channel, tuning and core parameters. New IDs, source lineage, seed and `chem_rupture` metadata make each derived event inspectable.

Omission operates on event identity, not on a global random mute probability. A recipe explicitly records omitted and protected event IDs, intentional silence windows, the selected source event, exact rational onset offsets and velocity scales. Events tagged `anchor` / `protected`, or marked with parameters `is_anchor` / `protected`, are automatically protected. The caller can add further protected IDs.

## 3. Source-break genealogy and fragment reassembly

**Module:** `src/reawarp/composition/break_genealogy.py`  
**Specification:** [BREAK_GENEALOGY_AND_REASSEMBLY.md](BREAK_GENEALOGY_AND_REASSEMBLY.md)

This layer operates on imported audio buffers, not generated MIDI events. `analyze_break_genealogy` uses the existing `auto_slice` transient detector and records each slice as a source-bound region with:

- a stable fragment ID and parent ID;
- exact half-open source frame offsets and split depth;
- RMS, peak, crest factor and zero-crossing-rate descriptors;
- a SHA-256 fingerprint binding the genealogy to its original sample data.

The source waveform is retained read-only. `subdivide_fragment` can split a region again using absolute source-frame boundaries; the parent remains available as provenance while its children become active leaves.

### Reassembly modes

| Mode             | Gesture                                                                                                 | Musical purpose                                                  |
| ---------------- | ------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| `cutup`          | Keep the opening and ending fragments fixed; permute internal fragments                                 | Preserve source recognition while changing internal phrase logic |
| `fracture`       | Form two asymmetric middle clusters, vary their order and separate them with silence                    | Create burst clusters and negative space from the actual break   |
| `stutter_return` | Repeat one short, high-crest source fragment with uneven durations, leave a gap, then resume the source | Build a local breakcore rupture with a readable return           |
| `reverse_call`   | Place a reversed copy after its original source fragment                                                | Let a source gesture answer itself                               |

`plan_fragment_reassembly` produces a deterministic serializable recipe. Each placement records the fragment ID, exact output frame, target duration, gain, reverse flag and gesture. `apply_fragment_reassembly` renders from the original source intervals and returns a placement-level ancestry map. A stale-source check prevents applying a recipe to a changed waveform.

The recipe does not store the waveform. The genealogy manifest is JSON-safe metadata; the original audio remains necessary for rendering. Duration changes currently use interpolation, and placements are deliberately non-overlapping.

## 4. Determinism, stale-source protection and budgets

Both layers are detached research transformations:

- symbolic recipes use rational beat positions and source-event fingerprints;
- audio recipes use integer frame positions and source-audio fingerprints;
- deterministic named random streams make same-source/same-seed plans reproducible;
- generated event and fragment/placement counts are bounded;
- source objects are not mutated.

Neither layer owns a Score candidate lifecycle, source registry, production worker or renderer. Production adoption should route validated ideas through the canonical M44 source and transformation architecture. Do not introduce a second candidate database or project format.

## 5. Listening experiments

### Symbolic phrase rupture

Use one 8- or 16-bar source break with an identifiable kick/snare relationship. Keep tempo, sample, gain, effects and surrounding arrangement fixed. Compare the source with `shatter`, `burst_gap`, `stutter_return` and `collapse`.

### Audio fragment reassembly

Use the **same imported waveform** for:

1. unchanged source;
2. `cutup`;
3. `fracture`;
4. `stutter_return`;
5. `reverse_call`.

Compare at matched playback level and in the same surrounding musical context. Record recipe ID, seed, source fingerprint and raw listening notes.

Review questions:

- Can the listener identify the source break after reassembly?
- Does the burst sound like a deliberate interruption rather than extra ornamentation?
- Is the gap perceptible as a structural gesture?
- Does the return feel earned and recognisable?
- Does the ratchet have an internal shape, or does it merely sound faster?
- Does reversed material answer the original gesture or simply obscure it?
- Are stable anchors still doing useful orienting work?

Do not select a winner using event count, entropy or a single scalar quality score. Structural tests validate timing and provenance; they do not establish artistic success.

## 6. Current limitations and next research

- The symbolic profiles still operate on `MusicalEvent` input; the audio reassembly layer is a separate prototype, not yet a combined score/audio transformation.
- Transient detection is a dependency-free energy-flux heuristic. It can miss soft attacks or split layered hits imperfectly; manual subdivision is available for refinement.
- Fragment descriptors are descriptive aids, not learned kick/snare/hat role labels.
- Audio reassembly currently uses non-overlapping placements. Crossfaded overlap, simultaneous fragment layers and multi-break genealogy remain future work.
- Duration changes use interpolation rather than a high-quality time-stretch engine.
- The audio genealogy layer uses `auto_slice`; it does not yet orchestrate the broader `apply_break_transforms` pipeline.
- No matched rendered listening study has yet been carried out.

Next research should focus on curated listening examples, stronger transient/role descriptors, recurrence-aware omission, accent inversion and cross-voice rupture. Only after the audio gestures have passed listening review should they be adapted to the production M44 candidate lifecycle.
