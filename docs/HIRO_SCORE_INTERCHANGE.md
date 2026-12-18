# HIRO vocal score interchange

Reawarp imports HIRO's `eli_lab_musical_score` schema v1 into its canonical `Score` model. The adapter is intentionally one-way at this stage: HIRO owns Japanese lyric/phoneme alignment and the vocal score; Reawarp owns arrangement, rhythmic development, production and sound design.

## Import

```python
from reawarp.score import Score, vocal_events

score = Score.from_hiro_file("hiro-vocal-score.json")
# Or pass an already decoded mapping:
# score = Score.from_hiro_interchange(document)

for event in vocal_events(score):
    print(event.onset_beats, event.pitch, event.parameters["lyric"])
```

The import preserves rational quarter-note beat positions, fractional MIDI pitch, velocity, articulation, tempo, meter, key signature, voice identity, Japanese lyric/phoneme, accent, line/section indices, section family/role and HIRO provenance. Section annotations are retained in `score.metadata["hiro_interchange"]["sections"]` and linked back onto each event through `section_id`, `section_name`, `section_family` and `section_role`.

The resulting object is a normal Reawarp `Score`. Use `score.save(...)`, the existing arrangement/score editing systems, and `score.export_midi(...)` as usual. MIDI export keeps the complete Reawarp event record in its Reawarp text metadata, including the Unicode vocal annotations.

## Dedicated vocal-event handling

Imported vocal notes are still `MusicalEvent(kind="note")` records, but carry both the `vocal` tag and `parameters["event_domain"] == "vocal"`. Query them with `vocal_events(score)`; inspect voice IDs with `vocal_voice_ids(score)`; retrieve the source section map with `vocal_sections(score)`.

Vocal events are symbolic by default. `ScoreRenderer` schedules and exposes them but does not send them through its generic sine fallback or the production instrument renderer. This avoids silently replacing the HIRO vocal part with a Reawarp synth patch. To render a supplied voicebank/resampler print or another explicit vocal source, inject a callback keyed by the vocal voice ID:

```python
result = ScoreRenderer().render(
    score,
    48_000,
    voice_renderers={"vocal": my_vocal_render_callback},
)
```

The callback receives the same `ScheduledScoreEvent` and automation control bus as other Reawarp voices and must return mono or stereo float audio with exactly the scheduled event's frame count. No UTAU/OpenUtau resampler is bundled in this adapter.

## Safety and fidelity boundaries

- The adapter rejects unknown schema versions, unknown voice references, unsupported event kinds, zero-length notes and pitches outside MIDI's 0–127 range.
- Beat positions remain exact `Fraction` values. Meter and tempo maps enter the native Reawarp timing model.
- HIRO sections are annotations, not Reawarp orchestration plans. They remain metadata; section references are added to vocal event parameters so Reawarp's existing role/section-aware control systems can address them.
- HIRO lyric and phoneme fields are never passed to Reawarp's melodic generator or rewritten during import.
- Rendering is opt-in for vocals. Symbolic notes remain available for arrangement and MIDI export even without rendered audio.


## Command-line workflow

Install Reawarp in editable mode, then import the HIRO JSON and optionally export the resulting canonical Score as MIDI:

```bash
reawarp-import-hiro hiro-vocal-score.json --output output/vocal.reawarp.json
reawarp-midi-export output/vocal.reawarp.json --output output/vocal.mid
```

The native Reawarp JSON retains all voice-event parameters and the HIRO provenance block. The MIDI file includes Reawarp event metadata so the Japanese lyric/phoneme fields remain recoverable when re-imported into Reawarp.
