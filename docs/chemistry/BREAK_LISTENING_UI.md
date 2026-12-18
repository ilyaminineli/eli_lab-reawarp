# CHEM-03 — Break Listening Lab UI

**Workspace:** COMPOSE → Break Listening Lab  
**Implementation:** `src/reawarp/ui/pages/break_listening_lab.py`  
**Backend:** `reawarp.composition.break_lab.run_source_break_listening_lab`

## Purpose

Bring the existing source-break research renderer into Reawarp's Qt application so that the algorithm can be auditioned and reviewed in its real form. The page is deliberately an adapter over the existing listening-lab service; it does not reimplement transient detection, fragment genealogy, reassembly, gain matching, WAV rendering or report generation.

## Workflow

1. Choose a mono or stereo PCM WAV source.
2. Set the root seed, transient threshold, minimum transient spacing and fragment limit.
3. Adjust the deliberate rupture gap and number of stutter repetitions.
4. Set the active-frame gate, makeup-gain limit and peak ceiling used by the existing matching stage.
5. Render the source reference and the four deterministic reassemblies.
6. Select each result to view its waveform/spectrogram, placement markers, level report, source/output frame ranges and fragment ancestry.
7. Record a human listening rating and notes for each version, then save `listening_evaluation.json`.

The render is executed through Reawarp's existing background `RenderWorker`, not the Qt event loop. Playback uses the shared `AudioPlayer`; the page does not create another audio device or transport.

## Existing algorithm surface

| Mode             | Gesture exposed in the UI                                        |
| ---------------- | ---------------------------------------------------------------- |
| Source reference | Original source order and timing with the common reference gain  |
| `cutup`          | Internal fragments reordered while opening/ending anchors remain |
| `fracture`       | Asymmetric clusters separated by intentional silence             |
| `stutter_return` | Uneven repeats of a selected source fragment, a gap and a return |
| `reverse_call`   | A source gesture answered by its reversed copy                   |

The placement table keeps both source and destination frame ranges visible. The fragment table exposes the source partition and descriptive RMS/crest measurements. The HTML report and JSON manifest produced by the backend remain available from the page.

## Constraints

- The current backend accepts PCM WAV files only.
- At least four detected leaf fragments are required to render the complete five-way set.
- The UI exposes a bounded subset of the backend's parameter ranges.
- Audio playback still depends on the existing optional SoundDevice/PortAudio installation.
- The listening review is human-authored evidence, not a model score or automatic winner.
- The UI does not change or promote any original project material.

## Verification

The chemistry test workflow installs the existing optional UI extra, compiles the new page and runs the new offscreen Qt smoke tests alongside the existing chemistry algorithm suite.
