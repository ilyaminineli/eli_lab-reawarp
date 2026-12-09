# CHEM-03 — Break Genealogy and Fragment Reassembly

**Workstream:** chemistry  
**Status:** source-audio research prototype; not production M44 integration  
**Module:** `src/reawarp/composition/break_genealogy.py`

## 1. Musical objective

The next CHEM-03 step moves from symbolic MIDI-like rupture events into actual imported break audio. The core question is no longer only _where should a note be added or removed?_ It becomes _which source region is being reused, how has it been changed, and what does its return mean inside the reconstructed phrase?_

A fragment is not an anonymous audio chunk. It is a source-bound interval with a stable ID, exact start/end frame positions, measured transient character and a parent relationship. Reassembly is a sequence of decisions over those fragments. The source waveform remains the authority.

## 2. Implemented genealogy model

`analyze_break_genealogy(audio, sample_rate, ...)` uses the existing `auto_slice` transient detector and creates a first-level partition of the source break.

Each `BreakFragment` records:

- Stable fragment ID, parent ID and split depth.
- Exact half-open source frame range.
- Split method (transient detection or manual subdivision).
- RMS, peak, crest factor and zero-crossing rate.

`BreakGenealogy` retains the original waveform as a read-only float32 array and calculates a SHA-256 fingerprint from its sample rate, shape and sample bytes. A source ID is derived from that fingerprint. Its JSON-safe `manifest()` records the lineage tree and fragment descriptors; it does not embed the waveform.

`subdivide_fragment(genealogy, fragment_id, boundaries)` adds child fragments using **absolute source-frame positions**. The parent remains in the tree as provenance, while its children become the active leaves for default reassembly. This supports progressive refinement from transient slices into smaller cuts without losing the relation to the original break.

## 3. Reassembly grammar

`plan_fragment_reassembly(...)` creates a deterministic, serializable recipe. `apply_fragment_reassembly(...)` renders it from the original source intervals and returns a placement-by-placement lineage map.

| Mode             | Behaviour                                                                                                                              | Intended musical effect                                  |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------- |
| `cutup`          | Keeps the first and last source fragments fixed; permutes the internal fragments                                                       | Make the break recognisable but structurally unfamiliar  |
| `fracture`       | Splits the middle into two asymmetric clusters, varies their internal order and inserts deliberate silence                             | Turn the break into separated bursts with negative space |
| `stutter_return` | Selects a short, high-crest source fragment, repeats it with an uneven duration contour, leaves a gap and resumes the remaining phrase | Create a local breakcore rupture with a readable return  |
| `reverse_call`   | Places a reversed copy after its original source fragment                                                                              | Make a source gesture answer itself                      |

All placement positions and durations are integer frame values. The default output duration is calculated from the chosen gestures; stutter and reverse-call arrangements may therefore be longer than the source. A caller can provide `output_frames`, but the budget must fit the complete recipe rather than silently truncating its return.

The audio renderer preserves mono/stereo channel layout, supports optional short edge fades, and does not normalise or limit the result. A recipe's silence windows remain literal zero-valued output ranges. It is intentionally not a project renderer or a production candidate service.

## 4. Provenance and reproducibility

A reassembly recipe records:

- Source ID, source fingerprint and sample rate.
- Algorithm version, mode and root seed.
- Each fragment ID, destination frame, duration, gain, reverse flag and gesture label.
- Intentional silence windows and a human-readable rationale.

Applying a recipe against a different source fingerprint raises a stale-source error. Each rendered placement records the fragment's source frame range, output range, ancestry chain and transformation label. Repeated or reversed material therefore remains traceable to the same source region.

The recipe can be serialized with `to_dict()` and restored with `ReassemblyRecipe.from_dict()`. The genealogy manifest contains metadata only; the source audio must remain available to render a recipe.

## 5. Example

```python
from reawarp.composition.break_genealogy import (
    analyze_break_genealogy,
    compose_fragment_reassembly,
)

genealogy = analyze_break_genealogy(
    imported_break_audio,
    sample_rate=48_000,
    threshold=0.18,
    min_interval_ms=28,
)

fractured = compose_fragment_reassembly(
    genealogy,
    mode="fracture",
    seed=4312,
    gap_ms=22,
)

stuttered = compose_fragment_reassembly(
    genealogy,
    mode="stutter_return",
    seed=4313,
    stutter_repeats=4,
)
```

Before selecting a mode, inspect `genealogy.manifest()` and listen to the unchanged source. If transient detection yields too few regions, refine a region explicitly with `subdivide_fragment`; do not invent extra slices merely to satisfy a target fragment count.

## 6. Validation and listening gate

Automated tests cover source partitioning, deterministic IDs, recursive ancestry, all four modes, frame bounds, recipe round-trip, stale-source rejection, channel preservation and immutable source handling.

These tests establish structural correctness, not artistic quality. The next listening experiment should render the original and all four reassemblies at matched gain and in the same arrangement context. Review whether the source break remains recognisable, whether the fractures feel intentional, whether repeated fragments have a rhythmic shape, and whether the return restores or transforms the original groove.

## 7. Current limitations

- Transient detection is a dependency-free energy-flux heuristic. It can miss soft attacks, split layered hits imperfectly or produce regions that need manual refinement.
- Fragment feature values are descriptive aids, not learned drum-role labels.
- The current modes use non-overlapping placements. Crossfaded overlap, simultaneous fragment layers and more complex multi-break genealogy are future research.
- Duration changes use interpolation when a fragment is shortened or expanded; this is a simple playback-rate transformation, not a high-quality time-stretch engine.
- No matched rendered listening study has yet been carried out.
- Integration remains the responsibility of the production branch's canonical M44 source and candidate lifecycle. Do not create a second registry, renderer or project format on `chemistry`.
