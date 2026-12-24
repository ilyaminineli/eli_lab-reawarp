# M47 — OpenAI Sound Material Integration

**Target branch:** `strategy/intelligent-creative-lab`  
**Status:** A0 complete; M47-A1 local import UI and provenance display implemented. Archive-level linkage remains open.  
**Reference:** OpenAI Sound System Card, published 23 December 2026.

## 1. Purpose

Use OpenAI Sound as an external, human-directed source of new audio material for Reawarp. The generated result is not a replacement for the canonical Score, deterministic synthesis, Chemistry, Sound Object Workshop, or offline production pipeline.

The governing loop remains:

`Authored intent → sound brief → external generation → local import → provenance → sound-object/material development → contextual audition → human decision`

OpenAI Sound is useful because a text brief can describe sound character and when individual events should occur. It can produce high-fidelity stereo sound effects, ambience, instrumental music, and scripted speech. Treat the result as source material to be inspected and transformed, not as an authoritative finished composition.

## 2. Verified capability boundary

According to OpenAI's current Help Center documentation:

- Sound generation is available in ChatGPT Work and Codex on web/desktop for eligible paid plans; ChatGPT use requires higher reasoning.
- The capability is **not currently available through the OpenAI API**.
- It generates new audio from text; it does not accept audio input as a reference or edit an existing recording.
- Instrumental music is supported, but standalone songs, lyrics and singing are not.
- Scripted synthetic speech is supported; voice cloning is not.
- Do not request imitation of a specific artist's style.

These constraints prohibit a direct in-process REAWARP provider for OpenAI Sound at this stage. Do not invent an endpoint, SDK, authentication flow, or automated download mechanism.

Official references:
- https://deploymentsafety.openai.com/sound
- https://help.openai.com/en/articles/20001764-generating-sound-in-chatgpt-and-codex

## 3. Integration architecture

### 3.1 External generation boundary

Generation happens in ChatGPT Work or Codex, outside the REAWARP Python runtime. The creator supplies a text brief and exports/downloads the resulting audio through the product's supported workflow.

REAWARP must not scrape the ChatGPT UI, automate a private browser session, store credentials, or depend on undocumented endpoints.

### 3.2 Local material import

The creator imports the generated file through the existing Sample Library. Reuse `SampleLibrary.index_file()`, its audio analysis/provenance path, source hashes, collections and genealogy. Do not create a second audio library.

The import must preserve the original generated file. Any conversion, resampling, slicing, normalization or Sound Object printing creates a new derived artifact with its own hash and lineage.

### 3.3 Provenance record

For every imported external generation, retain a sidecar/project metadata record with:

- provider: `openai_sound`;
- generation surface: `chatgpt_work` or `codex`, if known;
- creator-authored prompt, exactly as used;
- generation date/time, if known;
- original filename, format, sample rate, channel count and duration;
- SHA-256 of the untouched imported file;
- user-supplied work/project, role and contextual tags;
- explicit unknown values where information is unavailable.

Do not infer model revision, hidden generation parameters, prompt adherence, rights, or exact generation timestamps. Do not claim the provenance record verifies authorship or licensing.

### 3.4 Existing Reawarp consumers

- **M27:** use authored intent to define the sound's function and transformation permissions.
- **M31:** turn imported material into layered SoundObjectPatch candidates; preserve source identity separately from processing identity.
- **M37:** index descriptors and tags for transparent local retrieval; similarity is retrieval evidence, not identity or quality.
- **M36:** proposals derived from imported material remain detached and require explicit approval.
- **M32:** audition candidates in matched musical context; human listening notes remain human-authored.
- **M33:** only selected/frozen material enters deliberate arrangement and export.

No new Score schema, cloud dependency, or autonomous mutation path is required for this boundary.

## 4. Creative workflows

### A. Sound-object genesis

1. Define a specific role in M27: transient, body, tail, texture, ambience, transition, or another authored role.
2. Write a prompt describing physical/material character, scale, space, motion, stereo placement, duration and temporal events.
3. Generate externally in ChatGPT Work or Codex.
4. Import the untouched result into Sample Library.
5. Record prompt and file provenance.
6. Create one or more non-destructive M31 object variants.
7. Compare variants in their intended role and context.

### B. Sonic environment

Describe a continuous environment and discrete events separately in the prompt, with explicit timing and relative levels. Import the result as a specialist audio asset. Do not silently flatten it into Score events or claim individual layers are separately editable unless the exported result actually contains separate files/stems.

### C. Instrumental texture as material

Use instrumental generation for a texture, sustained bed, rhythmic field, or compositional counter-material. Treat it as a rendered source asset, not as a symbolic phrase. If note-level control is required, use existing Score/MIDI/synthesis workflows instead.

### D. Scripted voice as an authored sound object

Supply the exact script and explicit delivery intent. Keep the script and generated audio as separate provenance fields. No voice cloning or impersonation. Do not infer speaker identity from the synthetic voice.

## 5. Prompt contract

A reusable prompt should state:

1. **Function:** what the sound does in the work.
2. **Material and behaviour:** physical source, synthesis-like character, movement, density and evolution.
3. **Space:** distance, room, stereo width and perspective.
4. **Time:** total duration and event sequence using relative or explicit timestamps.
5. **Dynamics:** relative foreground/background relationships and transitions.
6. **Boundaries:** what must remain absent or separated, phrased as positive production intent where possible.
7. **Output intent:** one-shot, loop, ambience, instrumental texture, or scripted speech.

Prompts must not demand artist imitation, singing/lyrics, voice cloning, or editing/reference analysis of an uploaded recording.

## 6. Safety and review

The Sound System Card distinguishes unsafe speech content, unsafe vocal delivery, and unsafe non-verbal sound. A benign script can become inappropriate through delivery; non-verbal effects can themselves depict harmful content. Review both the prompt and the rendered result in context.

Do not use generated speech to impersonate a real person, deceive a listener, or simulate an authority figure to obtain secrets. Do not treat safety screening as a substitute for human review.

## 7. A0 implementation decisions

- [x] Confirm official product capability and limits.
- [x] Establish external/manual generation boundary because no public API is available.
- [x] Reuse SampleLibrary, M31, M36 and M32 rather than creating parallel systems.
- [x] Define prompt and provenance requirements.
- [x] Add a provenance-aware local import service using the existing SampleLibrary.index_file() path.\n- [x] Add the import workflow to the existing Sample Library UI.
- [ ] Persist the provenance sidecar in project archive export/reopen.
- [x] Add regression tests for metadata persistence, source immutability, unknown provenance, and invalid surface/timestamp values.\n- [ ] Verify the updated UI and importer tests in branch CI.
- [ ] Link selected external-generation provenance into project metadata and add project-archive round-trip coverage.
- [ ] Complete Windows desktop import and human listening acceptance.

## 8. Next implementation slice — M47-A1

The first UI slice is implemented. Remaining integration work:

- [x] optional import metadata fields for prompt and generation surface; provider is fixed to OpenAI Sound only within the explicitly labelled import action;
- [x] prompt text and generation surface fields;
- [x] source file is indexed using the existing `SampleLibrary.index_file()` path;
- [x] immutable source hash and provenance are stored alongside the asset without changing the audio bytes;
- project/archive export and reopen retain the record;
- [x] absent fields remain unknown rather than guessed;
- [x] ordinary non-AI sample import remains unchanged.
- [ ] carry selected asset provenance into `ReawarpProject.metadata` and verify archive export/reopen.

Acceptance requires tests proving that importing an external generation does not alter source audio, does not duplicate library assets, preserves metadata through archive round-trip, and works without network access.

## 9. Current UI behaviour

The Sample Library now has a dedicated **EXTERNAL GENERATION / OPENAI SOUND** row. Select the generation surface if known, paste the exact prompt if available, and choose the downloaded audio file. Indexing runs through the existing library worker. Imported material appears as the selected library result; the evidence panel shows provider, surface and prompt. The source file is not rewritten. No generated-at timestamp is supplied automatically because it is not reliably available from the exported file.

The library's SQLite record is persistent, but this does not yet mean that the provenance follows a source into every project archive. That requires an explicit project-level source relationship; it is the next slice, not an implied capability.

## 10. Non-goals

- No OpenAI Sound API adapter until an official API exists.
- No ChatGPT UI/browser automation.
- No automatic prompt submission or automatic downloading.
- No replacement for Score, MIDI, deterministic synthesis, Chemistry, or M31.
- No assumption that one generated stereo file contains separable stems.
- No automatic promotion into an active arrangement.
- No claim that generated material is automatically cleared for every intended use.
