# M47 — Sound Material Archive

**Target branch:** `strategy/intelligent-creative-lab`  
**Status:** M47-A0–A5 implemented: acquisition contract, OpenAI Sound adapter, archive data foundation, Material Browser annotations/relationships, generic origin-aware import and project-archive portability.  
**Reference:** OpenAI Sound System Card, published 23 December 2026.

## 1. Purpose

Build a curated, local-first archive of sound materials inside the existing Sample Library. OpenAI Sound is one human-directed acquisition source alongside field recordings, found audio, internal synthesis and other external tools. The generated result is not a replacement for the canonical Score, deterministic synthesis, Chemistry, Sound Object Workshop, or offline production pipeline.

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

## 8. M47-A1 — OpenAI Sound import (completed)

The specialized OpenAI Sound acquisition path is implemented in the existing Sample Library.

- [x] optional import metadata fields for prompt and generation surface; provider is fixed to OpenAI Sound within this explicitly labelled action;
- [x] source file indexed using the existing `SampleLibrary.index_file()` path;
- [x] immutable source hash and provenance stored alongside the asset without changing audio bytes;
- [x] absent fields remain unknown rather than guessed;
- [x] ordinary non-AI sample import remains unchanged;
- [x] snapshot selected asset provenance into `material_archive.json` and restore it to `ReawarpProject.metadata` on project reopen.

The remaining A1 acceptance is project-level provenance portability. Import integrity and local persistence are covered separately by the importer tests.

## 9. Current Material Browser and acquisition behaviour

The existing Sample Library now exposes two acquisition paths:

- **OPENAI SOUND / EXTERNAL GENERATION** — optional generation surface and exact prompt, followed by selecting the downloaded audio file. The specialized adapter retains OpenAI-specific provenance while also recording the generic origin.
- **OTHER MATERIAL ORIGINS** — explicitly select field recording, found audio/archive, internal synthesis, external generation or other, then choose a local audio file and optionally add creator-supplied session context.

Both paths use the existing library worker and SampleLibrary. The selected result displays source origin, human annotations, machine annotations and directional material relationships. **ADD HUMAN NOTE…** appends a curatorial note without editing audio or replacing computed analysis. No network access or automated generation is required.

The SQLite archive records persist locally. They do not yet automatically follow source assets into every exported project archive; that remains the next portability task.

## 10. Non-goals

- No OpenAI Sound API adapter until an official API exists.
- No ChatGPT UI/browser automation.
- No automatic prompt submission or automatic downloading.
- No replacement for Score, MIDI, deterministic synthesis, Chemistry, or M31.
- No assumption that one generated stereo file contains separable stems.
- No automatic promotion into an active arrangement.
- No claim that generated material is automatically cleared for every intended use.


## 11. M47-A2 — Archive data foundation

The first archive layer extends the existing SampleLibrary SQLite database. It does not introduce a second database, replace asset indexing, or move audio blobs into SQLite.

### Material identity

An indexed audio asset remains the canonical material file record. Its existing path, SHA-256, technical descriptors, tags, metadata and analysis provenance remain authoritative. The archive adds two relational layers:

- **Material annotations** — append-only statements attached to an asset. Every record identifies its author type as `human` or `machine`, a namespace, JSON value, optional author label and timestamp. Human interpretation is never overwritten by machine analysis; revisions are new records.
- **Material relationships** — typed, directional links between two assets, with optional JSON evidence. Examples include `derived_from`, `resembles`, `same_recording_session` and `used_in_project`. Relationship names are an open vocabulary. Similarity evidence describes why two assets were surfaced together; it is not an artistic score or identity claim.

The schema is additive and created with `CREATE TABLE IF NOT EXISTS`, so existing library databases gain the new tables when opened without rebuilding the asset catalogue.

### Python interface

```python
library.add_material_annotation(
    asset_id,
    author_type="human",
    namespace="character",
    value={"words": ["brittle", "distant"]},
    author="curator",
)

library.add_material_annotation(
    asset_id,
    author_type="machine",
    namespace="computed_descriptor",
    value={"spectral_centroid_hz": 2340.0},
)

library.link_materials(
    source_asset_id,
    derived_asset_id,
    relation_type="derived_from",
    evidence={"operation": "granular_resynthesis", "seed": 42},
)
```

Read APIs: `list_material_annotations()` and `list_material_relationships()`. Relationships can be queried as incoming, outgoing or both. Repeating the same directed relationship updates its evidence without creating a duplicate; annotations remain append-only.

### Deliberate boundaries

- No automated semantic labelling is asserted as artistic meaning.
- No similarity score is stored as quality, value, or material identity.
- No audio is rewritten by annotation or relationship operations.
- No new cloud service, generation API, or network dependency is introduced.
- Collections and existing asset tags remain available for curatorial groupings; the new relationship layer is for explicit links between individual materials.

### Acceptance added

- [x] Additive SQLite schema for material annotations and relationships.
- [x] Typed Python records and SampleLibrary read/write methods.
- [x] Human and machine annotations are separately queryable and append-only.
- [x] Relationships preserve direction and explanatory evidence.
- [x] Duplicate links are idempotent; self-links and missing assets are rejected.
- [x] JSON data is validated rather than silently stringified.
- [x] Regression tests cover persistence, separation, directionality, validation and idempotence.
- [x] Project archive export/reopen retains annotations and relationships.
- [ ] Library UI exposes annotations and relationship navigation.
- [x] Generic acquisition workflow records origin for field recordings, found audio, internal synthesis and external generation as well as OpenAI Sound.


## 12. M47-A3 — Material Browser archive surface

The existing Library result selection now reads the archive records for the selected indexed asset and displays three distinct sections:

- **Human annotations** — curator-authored notes, including the namespace and optional author.
- **Machine annotations** — computed or machine-produced records, kept visibly separate.
- **Material relationships** — directional source-to-target links, relation type and stored evidence.

The `ADD HUMAN NOTE…` action appends a `curatorial_note` annotation through `SampleLibrary.add_material_annotation()`. It does not edit the source file, replace computed analysis, or overwrite previous notes. The action is available only while an indexed Sample Library result is selected; bundled and manifest-only browser entries remain read-only.

### Acceptance added

- [x] Show human and machine archive annotations separately in the existing Library evidence panel.
- [x] Show related material names, relationship type and evidence.
- [x] Add human curatorial notes without modifying source audio or machine records.
- [x] Keep annotation action disabled for non-indexed browser entries.
- [x] Add UI regression coverage for archive display and note persistence.


## 13. M47-A4 — Generic material acquisition

Acquisition is now origin-first rather than provider-first. The reusable `import_material_asset()` function lives in `reawarp.library.acquisition` and records an explicit `material_origin` object alongside the existing indexed asset. Supported origin values are:

- `field_recording`
- `found_audio`
- `internal_synthesis`
- `external_generation`
- `other`

Optional source references and creator-supplied details are retained as provenance. Values must be JSON-compatible; the importer does not infer the source, session, creator intent or rights status. Origin is also indexed as tags for ordinary Library search.

The Library now offers **IMPORT OTHER MATERIAL…** with an explicit origin selection and optional creator note. The OpenAI Sound import remains available as a specialized path that retains its exact prompt and generation-surface fields while also writing the common `material_origin` record. Both paths use the same SampleLibrary and preserve the source file.

### Acceptance added

- [x] Generic local import API for field recordings, found audio, internal synthesis, external generation and other sources.
- [x] Explicit origin and optional creator context; no inferred provenance.
- [x] Generic acquisition action in the existing Library workspace.
- [x] OpenAI Sound import routed through the generic origin model without losing legacy provenance fields.
- [x] Regression tests cover origin values, source integrity, metadata validation and UI import.


## 14. M47-A5 — Project archive portability

When the local Sample Library database exists, project export now matches configured source assets by their canonical source path and verifies the SHA-256 before snapshotting archive records. The export writes a `material_archive.json` sidecar containing:

- indexed project material identity and content hash;
- generic material origin and OpenAI-specific generation provenance where available;
- human and machine annotations as separate records;
- typed, directional relationships and their evidence;
- minimal identity summaries for related materials whose audio is not part of the project.

The sidecar is included in the project's normal integrity manifest. `ReawarpProject.load()` validates its schema and safe relative path, then restores the snapshot under `project.metadata["material_archive"]`. This is a portable provenance snapshot, not an implicit merge into the receiving machine's Sample Library and not a copy of additional audio payloads.

If a project is re-exported after reopening on a machine without the original library database, the saved archive snapshot is retained. No live database is required to read the exported records.

### Acceptance added

- [x] Match project source files to library records by canonical path and verify the content hash.
- [x] Export origin, human/machine annotations and directional relationships.
- [x] Preserve related-material references without pretending their audio is bundled.
- [x] Include the sidecar in the project integrity manifest.
- [x] Validate and restore the sidecar on project reopen.
- [x] Preserve the snapshot when re-exporting without access to the originating library.
- [x] Add project export/reopen regression coverage.
