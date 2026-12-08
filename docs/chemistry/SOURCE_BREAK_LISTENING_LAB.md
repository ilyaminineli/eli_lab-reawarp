# CHEM-03 — Source-Break Listening Laboratory

**Status:** local research tool on `chemistry`  
**Command:** `reawarp-break-lab`  
**Implementation:** `src/reawarp/composition/break_lab.py` and `src/reawarp/cli_break_lab.py`

## Purpose

This lab turns one imported break into a controlled listening experiment. It exports the source reference beside four established reassemblies and one isolated handoff comparison, makes the fragment map inspectable, and provides a place to record listening judgements.

The six listens are:

1. **Source reference** — original source order and timing; only a common playback gain is applied for output headroom.
2. **Cutup** — opening and ending anchors remain fixed while the internal fragments are reordered.
3. **Fracture** — the middle material forms two irregular clusters separated by intentional silence.
4. **Stutter return** — one short, high-crest fragment becomes an uneven repeated gesture, followed by a gap and source return.
5. **Reverse call** — an original fragment is answered by its reversed form.
6. **Cutup handoff** — the exact same cutup order and seed as item 2, but with a short equal-power overlap at each adjacent boundary. This isolates the transition treatment rather than changing the fragment order.

The first four transformations all refer to the same detected source genealogy. The sixth listen is a controlled comparison against the cutup render, not a new fragment-order algorithm.

## Bundled source collection

The repository includes a dedicated pre-recorded corpus under samples/Breaks. The desktop Break Listening Lab discovers its PCM WAV files automatically and presents them in a family-aware selector:

| Family folder | Recordings |
| ------------- | ---------: |
| org_2         |         26 |
| org_3         |         19 |
| warp_1        |         40 |
| **Total**     |     **85** |

The family and numeric variant are catalogue labels from the directory structure; they are not automatic judgements about the break's musical role or quality. The selector is populated from the files present on disk, so additional numbered WAVs become available without editing a hard-coded list. The selected sample is preloaded when the desktop page opens. Use the IMPORT WAV control to substitute an external PCM WAV.

When a bundled break is rendered, manifest.json and the offline HTML report retain its collection, family, variant and path relative to samples/, alongside the audio fingerprint and exact fragment lineage. The lab renders from the source WAV and never modifies the bundled recording. The separate samples/Iro procedural entity and drum-kit assets are not mixed into this break-source selector.

## Run it

Install the project in editable mode with its normal development dependencies:

```powershell
python -m pip install -e ".[dev]"
```

Then render a lab from a PCM WAV source:

```powershell
reawarp-break-lab "path/to/source-break.wav" --output-dir "output/break-lab/source-break" --seed 4312
```

The lab accepts mono or stereo PCM WAV input. It does not currently depend on SoundFile; the repository's WAV reader and writer are used. It requires at least four detected leaf fragments because all four modes must be rendered from the same source analysis.

Useful adjustments:

```powershell
reawarp-break-lab "source-break.wav" --output-dir "output/break-lab/source-break" --threshold 0.14 --min-interval-ms 22 --gap-ms 26 --stutter-repeats 5 --peak-ceiling-dbfs -1 --seed 4312
```

If transient detection finds fewer than four regions, first try a lower `--threshold` or `--min-interval-ms`. Inspect the fragment map before interpreting the reassembly comparison. A fragment boundary is a signal-analysis decision, not a guarantee that a musical hit was isolated perfectly.

## Output folder

The run writes:

| File                     | Contents                                                                                      |
| ------------------------ | --------------------------------------------------------------------------------------------- |
| `source_reference.wav`   | Reference with common playback gain only                                                      |
| `01_cutup.wav`           | Source-fragment cutup                                                                         |
| `02_fracture.wav`        | Clustered rupture with deliberate gaps                                                        |
| `03_stutter_return.wav`  | Uneven micro-fragment repetition and return                                                   |
| `04_reverse_call.wav`    | Fragment call and reversed answer                                                             |
| `05_cutup_crossfade.wav` | Same cutup recipe with equal-power adjacent handoffs                                          |
| `manifest.json`          | Source fingerprint, analysis settings, recipes, exact frame ranges, lineage, and level report |
| `index.html`             | Offline listening and visual experiment page                                                  |

Open `index.html` in a browser. It contains audio players for all five WAVs, source waveform boundaries, fragment descriptors, each reassembly's output-to-source placement map, and an evaluation form. Export the form as `listening_evaluation.json`; it records the source fingerprint and seed so the notes can be associated with the exact experiment.

## Level matching method

The lab uses **active-frame RMS matching**. For each buffer, it measures per-frame RMS and excludes near-silent frames relative to the loudest frame. This avoids measuring deliberate gaps as a reduction in musical level and then compensating by making the remaining fragments louder.

The source reference and all five variants share a common target active RMS. The source reference may receive a common attenuation if its peak exceeds the configured ceiling. Variants are adjusted toward that target, subject to:

- a configurable sample-peak ceiling (default `-1 dBFS`);
- a maximum makeup-gain limit (default `+12 dB`).

The manifest reports pre- and post-match active RMS, sample peak, crest factor, applied gain and any peak/makeup limitation. A track marked `peak-limited` or `makeup-limited` did not reach the exact reference active RMS. Do not describe such a comparison as perfectly level matched; review its reported delta or change the source/limits.

This is sample-peak protection, not true-peak metering or a loudness-standard LUFS measurement. No limiter is inserted, and the sample dynamics are not compressed.

## Desktop workspace

Install the desktop dependencies and launch Reawarp:

```powershell
python -m pip install -e ".[m4]"
reawarp-gui
```

The same research service is also available from the Reawarp desktop application under **COMPOSE → Break Listening Lab**. The page runs the render in a background worker, lists all six listens, exposes the isolated handoff duration, shows a waveform with placement markers, exposes the source-fragment and placement-lineage tables, and stores a separate human review JSON beside the experiment.

The desktop **FRAGMENT A/B AUDITION** panel uses the level-matched `source_reference.wav` for A and the selected reassembled output for B. Select a lineage row to choose the exact source and output frame ranges. You can play A, play B, or play the sequence A → B with a short separator; the repeat option repeats the selection four times. This keeps the fragment comparison within the main application as well as in the standalone HTML report.

## Handoff transition experiment

The sixth listen reuses the cutup seed and exact same fragment order, then applies an **equal-power crossfade** only where two placements are adjacent. Intentional gap boundaries are left untouched. The overlap is bounded by half the duration of each neighbouring fragment, so incoming and outgoing transitions on a short fragment cannot collide or create a three-way overlap.

Set the desktop field or CLI option `--handoff-crossfade-ms` to adjust the overlap from 0 to 80 ms. Zero disables the treatment. Every transition records its placement indexes, curve, and exact output-frame interval in the recipe and manifest. The offline waveform marks each overlap region. The transition renderer adds the two gain-shaped fragments only inside the recorded overlap; established modes without transitions preserve their original non-overlapping scheduling and edge-fade behaviour.

This is a controlled comparison, not an automatic claim that equal-power is always best. Listen for transient smearing, doubled attacks, phase interaction, and whether the handoff feels more connected than the original cutup. The source reference and all variants use the same active-RMS matching method; peak limits still apply.

## Focused A/B fragment audition

The offline report also includes a focused A/B player. Choose a transformation and either the whole phrase or one of its individual output placements.

- **A** plays the corresponding untouched source region.
- **B** plays the selected reassembled output placement.
- **Switch A/B** changes sides while preserving the normalized position within each region, even when the source fragment and its transformed placement have different durations.
- **Loop selected region** repeats only the selected source fragment or output placement.
- The audition buttons attached to each lineage entry select that placement and start B immediately.

This is especially useful for comparing a source transient with its reversed answer or for hearing individual repeats inside `stutter_return`. Native track players and the focused audition player pause one another to avoid accidental layered playback.

The A/B audition does not time-align separate fragment occurrences to a shared beat grid; it compares the selected source interval and output placement at their own native playback rates. The source-frame and output-frame values remain available in the manifest.

## Listening rubric

Rate each transformation from 1 (weak / unclear) to 5 (compelling / clear):

- **Source identity:** does it still feel related to the source break?
- **Rupture intention:** does the disruption feel composed rather than arbitrary?
- **Rhythmic character:** does it produce a distinctive phrase or breakcore gesture?
- **Negative space:** do gaps and returns contribute to the groove?
- **Overall compellingness:** would you keep or develop this transformation?

Use free-text notes to describe what happened in listening terms: recognisable hits, groove shift, energy, surprise, awkward cut, compelling return, loss of source identity, and so on. A score is not a substitute for those observations.

Compare at the same playback level and in the same arrangement context. The four rendered files may have different durations; do not time-stretch them merely to force equal lengths, since that would change the musical experiment.

## Current boundary

This is a local analysis and listening aid, not a production UI, project format, source registry or M44 candidate service. It does not yet test multi-layer fragment stacks, multi-break genealogy, automatic role labels or high-quality time stretching. The single-boundary equal-power handoff is the first bounded overlap experiment; broader overlap grammars should still wait for listening evidence.

## Family-wide audition matrix

The family matrix reuses this same six-track renderer. It does not introduce a second analysis or gain-matching implementation.

Run a balanced first pass:

```powershell
reawarp-break-matrix --output-dir "output/break-family-matrix" --per-family 3 --seed 4312
```

The default chooses three evenly spaced numbered variants per family (first, middle and last): nine recordings across org_2, org_3 and warp_1. To select one or more families:

```powershell
reawarp-break-matrix --family org_2 --family warp_1 --per-family 5 --output-dir "output/break-family-matrix"
```

To process the complete collection:

```powershell
reawarp-break-matrix --all-recordings --output-dir "output/break-family-matrix-all"
```

The output contains:

| File                | Contents                                                                                            |
| ------------------- | --------------------------------------------------------------------------------------------------- |
| index.html          | Combined family comparison with six audio players per recording and links to detailed fragment maps |
| matrix.csv          | One row per source/track with fragment, duration, placement, gap, overlap and level-match metrics   |
| matrix.json         | Complete selection, shared settings, per-source results, technical rows and method declaration      |
| family_summary.json | Per-family technical aggregates by render mode                                                      |
| sources/            | Individual six-track lab folders, source manifests and fragment-lineage reports                     |

Selection is deterministic. With three per family it chooses evenly spaced numbered variants rather than simply taking the first three. The all-recordings option processes every WAV discovered below samples/Breaks. Failed sources remain explicit failed entries while the rest of the matrix continues.

All sources use the same transient threshold, minimum interval, fragment limit, gap, stutter count, handoff duration, active-RMS gate, peak ceiling, makeup-gain cap and bit depth. The same root seed is used for each source, and each existing lab derives its mode seeds through the established deterministic seed stream.

**Level comparison policy:** each source's six renders are matched to that source's own source reference. The original recordings are not normalised against one another. This preserves source-to-source level differences while keeping transformation comparisons internally controlled. A render that reaches a peak or makeup-gain limit remains labelled as such in the CSV and report.

The family aggregates are technical observations, not musical rankings. They report fragment counts and durations, placement counts, intentional silence, overlap counts and RMS-match deviations. Use the individual audio players and lineage reports to decide whether a family merits experiments such as shorter adaptive crossfades, transient-aware handoffs, fragment-length-conditioned transitions or phrase-return grammars. The matrix does not automatically select or promote any of those algorithms.
