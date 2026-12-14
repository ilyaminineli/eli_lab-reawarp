# HIRO Vocal Production

Reawarp's HIRO workflow treats the Japanese vocal composition as a source layer, not as material for the accompaniment generator to rewrite.

## Production model

A `VocalProductionSession` contains two independently serialized score layers:

- **HIRO vocal source** — the original note events, rational beat positions, durations, pitches, articulations, lyrics, phonemes, voice manifest, section references, tempo map and meter map. A canonical SHA-256 fingerprint covers the vocal events and their musical-time context.
- **Reawarp accompaniment** — a separately generated score. Its notes, rhythms, patterns and seeds can be regenerated without passing the vocal source through an edit, quantize, mutation or variation operation.

The combined score is constructed only for render/export. Original HIRO vocal events are copied unchanged into it. The generated accompaniment is namespaced and carries provenance pointing back to the vocal fingerprint. A session refuses an accompaniment whose recorded source fingerprint belongs to another vocal source.

The workflow reads the HIRO key signature and vocal register to guide Reawarp's tonal centre and register. Where the key is unavailable, it uses duration-weighted vocal pitch classes as a fallback. A section-aware bass anchor provides a restrained tonal floor, and Reawarp's own arrangement engine develops drums, break material, textures and optional melody around it. Generated events inherit the relevant HIRO section identifiers and names.

## Counterline behaviour

`--counterline answer_gaps` is the default. Reawarp's generated melody is retained only where it does not materially overlap the vocal notes, leaving room for instrumental responses.

`--counterline support` keeps the generated melody but attenuates events according to their overlap with the vocal line.

`--counterline off` disables the generated melody entirely. Percussion, bass and texture development remain available.

The bass anchor follows the imported meter and section boundaries. Generated ambience and noise texture are shaped by broad section labels (for example intro/outro, bridge/build, chorus/hook or breakdown/void). These are arrangement heuristics, not edits to the HIRO source.

## Workflow

Install Reawarp and the optional MIDI exporter dependency:

```bash
python -m pip install -e ".[midi]"
```

Create a locked session from HIRO's `eli_lab_musical_score` JSON export:

```bash
reawarp-vocal-production create hiro-vocal-score.json --session song.vocal-session.json
```

Develop the first accompaniment:

```bash
reawarp-vocal-production develop song.vocal-session.json \
  --output song.developed.vocal-session.json \
  --seed 7318 \
  --counterline answer_gaps
```

Generate a new candidate while preserving the same source vocal fingerprint:

```bash
reawarp-vocal-production develop song.developed.vocal-session.json \
  --output song.hats-variation.vocal-session.json \
  --regenerate hats \
  --variation 2
```

Render the session:

```bash
reawarp-vocal-production render song.developed.vocal-session.json \
  --output-dir output/song \
  --vocal-audio rendered-vocals.wav
```

The vocal WAV should be rendered by the voicebank host used with HIRO (for example UTAU/OpenUtau) and exported at the session's configured sample rate. The default session rate is 48 kHz. Reawarp will reject a rate mismatch rather than silently resampling or stretching the vocal print. The file is placed as a separate `vocal_audio` stem from sample zero; any leading silence in the WAV is therefore preserved. The symbolic HIRO notes remain in `score.json` and the optional MIDI export.

A one-command create/develop/render path is available:

```bash
reawarp-vocal-production build hiro-vocal-score.json \
  --session song.vocal-session.json \
  --output-dir output/song \
  --seed 7318 \
  --vocal-audio rendered-vocals.wav
```

Use `--no-midi` when the optional `mido` dependency is not installed. `--no-stems` and `--no-master` suppress those audio exports independently.

## Deliberate vocal revision

Do not edit a session's serialized vocal layer in place. Make the intended lyric, phoneme, note or timing change in HIRO and export a new interchange document. Then explicitly accept it:

```bash
reawarp-vocal-production revise song.developed.vocal-session.json \
  hiro-vocal-score-revised.json \
  --output song.revised.vocal-session.json \
  --confirm-vocal-edit \
  --reason "phoneme and note timing correction in HIRO"
```

The command requires `--confirm-vocal-edit`. Accepting the new source computes a new fingerprint and invalidates the previous accompaniment because its arrangement was composed for the old vocal. Generate a new accompaniment after the revision.

Python callers can use the same gate:

```python
from reawarp import VocalProductionSession
from reawarp.score import Score

session = VocalProductionSession.from_hiro_file("hiro-vocal-score.json")
session = session.with_accompaniment(
    seed=7318,
    counterline_policy="answer_gaps",
)
session.save("song.vocal-session.json")

# After editing and re-exporting the vocal score from HIRO:
revised_score = Score.from_hiro_file("hiro-vocal-score-revised.json")
revised = session.accept_vocal_revision(
    revised_score,
    confirm_vocal_edit=True,
    reason="phoneme correction",
)
revised.save("song.revised.vocal-session.json")
```

## Fidelity and current boundaries

- The imported vocal note records, lyrics, phonemes, rational onset/duration values, articulations and source IDs are not quantized or transformed by accompaniment generation.
- Tempo-map beat positions are retained for the combined render. Reawarp's accompaniment planner uses the initial HIRO tempo to construct its beat-domain material; the combined renderer then follows the original HIRO tempo map.
- A single stable time signature is currently required for accompaniment generation. A multi-meter HIRO source is rejected before generation instead of being approximated.
- The accompaniment generator currently accepts an initial tempo of 60–220 BPM and a rendered session of at most 180 seconds. Unsupported sources are rejected without changing their stored HIRO layer.
- Reawarp does not render UTAU/OpenUtau voicebanks. The voicebank host produces the vocal WAV; Reawarp aligns and mixes that supplied print as an independent stem.
- MIDI export contains the symbolic score layer and lyric/phoneme metadata. It is not a substitute for the voicebank-rendered vocal WAV.

The HIRO import contract is documented separately in [HIRO score interchange](HIRO_SCORE_INTERCHANGE.md).
