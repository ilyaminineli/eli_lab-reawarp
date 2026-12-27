# Reawarp — milestone history and implementation status

**Canonical milestone record · 26 November 2026**  
This is the single maintained source for milestone scope, current implementation status, compatibility decisions and outstanding acceptance work. Code and tests are authoritative if documentation differs from behaviour.

## Product direction

Reawarp is an offline-first, deterministic mathematical composition and sound-design laboratory for IDM, broken rhythms, hybrid instruments and evolving arrangements. It is not a general-purpose DAW or a live plug-in host.

The project path is:

`GenerationConfig → Composition / Role Plan → Canonical Score → Dry Stem Render → FX Routing + Automation → Project Archive + Provenance`

Event-backed voices are planned into a rational-beat Score and scheduled by ScoreRenderer. Noise texture and ambience remain specialist whole-field passes represented symbolically in the Score. Dry stems and source assets remain the immutable source material for downstream production.

## Current repository verification — 7 December 2026

The audited `main` baseline is `9f0801ed8bca74bcd57b21846ffe76aa4c3b5801` (1 December 2026). The recursive tracked tree contains 307 entries and no `tests/` or `test/` paths. Although `pyproject.toml` sets `testpaths = ["tests"]`, pytest finds no files there.

- [Main CI run #556](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/46758875303) and [strategy PR run #557](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/47736880539) both fail at pytest collection across Windows and Linux Python 3.10–3.12.
- Dependency installation and package compilation passed; pytest reported no files in `testpaths`, Linux exited with code 5, and later smoke/benchmark steps were skipped.
- This is a test-suite/repository-integrity blocker, not an observed functional assertion failure. Until the suite is restored and collects non-zero tests, this ledger records source-level implementation status only; automated coverage must be considered unverified.

The verified M27 Generator consumer is present: `CompositionIntentEditor` is mounted in `MainWindow`, brief data is passed into `ReawarpEngine.generate`, resolved intent is persisted to project metadata, and saved intent is restored on load. The executable mutation adapter remains GenerationConfig-level; scheduled event/pattern/phrase/section-local mutation is still follow-on work.

See [Strategic Reassessment — 7 December 2026](STRATEGIC_REASSESSMENT_2026_12_07.md) for evidence, CI links and updated execution priorities.

## Current status

| Area                                                             | Status                                                                              | Remaining qualification                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| ---------------------------------------------------------------- | ----------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Deterministic composition and source roles                       | Implemented                                                                         | Musical judgement remains a listening task                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Score-first event rendering                                      | Implemented                                                                         | Whole-field texture and ambience remain specialist passes                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Score automation, harmony and orchestration                      | Implemented                                                                         | Subjective listening remains separate                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| Sound objects and hybrid instruments                             | Implemented                                                                         | Full graphical patch-authoring UI is not claimed                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Role-aware mixer and fixed returns                               | Implemented                                                                         | Target-Windows Pyo listening remains open                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Variation browser and candidate genealogy                        | Implemented                                                                         | Candidate selection remains human-authored                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| M24.1–M24.4 DSP research                                         | NumPy reference APIs and CI coverage                                                | Not default production inserts; listening and target profiling remain open                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| M24.6 feedback network                                           | Standalone NumPy implementation delivered                                           | Listening and target-Windows 30/180-second profiling remain open                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| M24.5 sidechain routing                                          | Core offline implementation delivered                                               | Human listening and target-Windows performance sign-off remain open                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| M25 portability and project durability                           | Implementation complete; prior short CI acceptance passed                           | Target-Windows long benchmark and declared resource budgets remain open                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| M26 production FX variations and delivery export                 | Implemented; this change simplifies the delivery handoff                            | Linux Python 3.10–3.12 smoke and Windows regression jobs passed on the implementation commit; local Pyo/audio listening and human musical acceptance remain separate gates                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| M27 artistic intent and mutation contracts                       | Implemented — Generator / GenerationConfig workflow delivered                       | Versioned brief and contract model with public API; Generator intent editor for question, listening mode, A/B/C materials, anchor, contrast, pitch world, ending and mutation permissions; strict source-family resolution; explicit bounded exploration with one deterministic field seed per contract/field; GenerationConfig validation; project provenance and loader integrity checks; legacy projects remain unstructured without write-back. Score-native event/phrase mutation schedules remain a separate follow-on; current adapter applies each permitted GenerationConfig field once per generation.                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| M28 phrase grammar and frozen candidates                         | In progress; core model, Workbench, contextual audition and matched A/B implemented | Score-native rational-beat phrases, motif-family identity/provenance, deterministic candidate batches, phrase editing, freeze/branch/restore and contextual comparison are present. Broader edge-case and musical acceptance remain open. M31 core is now delivered; M28's sound-object-aware phrase transformations are still a follow-on integration, not a blocked prerequisite.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| M29 perceptual orchestration and attention map                   | In progress; render-facing Focus/Recede and gesture-aware MIDI export implemented   | Semantic attention roles/descriptors, rational-beat spans and hand-offs, evidence-led competition prompts, human review provenance, intentional-merge suppression, mono/low-volume audition, plus reversible Score-provenanced render gestures for deterministic non-anchor thinning, phrase-bounded note articulation/extension, optional register shift and pan/stereo-width shaping. MIDI export mirrors note population, register and gate changes, writes pan as CC 10, and preserves omitted source events plus gesture provenance for canonical Reawarp reimport. Kick/sub and tagged anchors are protected; CC 10 is channel-wide (roles sharing a MIDI channel share pan state), and stereo width remains metadata-only in standard MIDI 1.0; phrase-aware SPACE/ECHO sends now follow reversible role/span gestures with eased Score-tempo-aware phrase edges, composing with existing send routing/automation; direct stem gain, return chains and whole-field ambience/texture remain unchanged. Broader musical listening acceptance remains open. |
| M30 transition and ending grammar                                | Implemented; human listening sign-off open                                          | Versioned three-phase TransitionPlan compilation and exact-beat transition actuation; bounded immutable SectionMemory (default 12, max 64) with M20/M28 phrase validation, motif/role history, transformation lineage, compact energy/density summaries, expectations and return opportunities; versioned EndingPlan/EndingDirector for delayed return, transformed reprise, interrupted cadence, residue, dissolve and hard stop. Transition/ending markers and metadata are fingerprinted, deterministic, Score-round-trippable and silent; source audio events remain unchanged. Formal listening acceptance remains open.                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| M31 sound-object workshop and resampling lineage                 | Core implementation delivered; human listening acceptance open                      | Dedicated editor over M21 SoundObjectPatch/editor model and HybridVoiceRenderer; immutable content-addressed patch revisions; aligned layer audition; role-specific processing identities; non-destructive new WAV prints with ResampleRecord lineage, source/transform/output hashes, renderer version/settings and seed. Optional coherent-family generation, direct phrase/stem/FX-stage printing and contextual matched-level A/B remain follow-on work.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| M32 critical listening workbench and contextual evaluation       | Core implementation delivered; human listening acceptance open                      | Disposable Score/context auditions, percentage role subtraction, invariance removal probes, undo/redo review history, register changes on temporary Score copies, optional signal diagnostics with evidence/severity, project/candidate/level provenance, 10 human listening prompts and JSON/Markdown archive report exports. Full-FX candidate A/B transport, role-aware spectral diagnostics and real-composition listening sign-off remain open.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| M33 arrangement editor, manual composition and print-to-track    | Core implementation delivered; human listening acceptance open                      | Score-native phrase arrangement with rational-beat move/duplicate/trim/reorder/mute/layer exchange/candidate replacement, freeze/branch/revert, M30 cue editing/relinking, bounded undo/redo and full edit audit; offline dry Score prints carry SHA-256/source-event lineage and are verified/copied into project export. Ten human finishing checks are persisted. Full human listening, target-Windows acceptance and production assessment of dry prints remain open.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| M34 audio-conditioned composition and advanced DSP research gate | Research reviewed; implementation deferred                                          | Audit found a plausible gap in time-varying audio-feature curves for phrase-level macro conditioning, but no concrete real-composition need or listening benefit is yet demonstrated. Synthetic order-reversal baseline and objective future acceptance contract are recorded in M34_RESEARCH_GATE.md. No production feature work approved.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| M24.5 sidechain and envelope routing                             | Core implementation delivered; listening sign-off open                              | Schema-v4 one-way source-detector to target-gain routes, peak/RMS detection, threshold/ratio, capped reduction, attack/release smoothing and hysteresis; FX Routing editor add/update/remove; mute/solo gating; pre-insert target ducking and source/route provenance. Human listening remains open.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| M24.6 feedback networks                                          | Core implementation delivered; listening/profile open                               | Standalone fixed four-line orthogonal FDN, contractive feedback gain, deterministic decay estimate, hard tail cap, reset/panic/cancel, static peak guard and block-memory bound. No M22 routing integration.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| M24.7 parallel processing branches                               | Research gate retained; no implementation approved                                  | The current model has wet/dry serial-stage mixing, one serial insert path per stem and two shared wet-only SPACE/ECHO returns. Per-stem independent parallel chains are not expressible, but no real composition has demonstrated that this matters. Reopen only with a failing baseline and a matched-level listening case; see [M24.7 gate](M24_7_PARALLEL_BRANCHES.md).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |

**Latest relevant CI verification:** the most recent main-branch run inspected is [run #556](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/46758875303) on `9f0801e`; the strategy branch run is [run #557](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/47736880539). Both fail at pytest because the configured `tests/` path contains no tracked test files. The earlier passing [run 45868070414](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/45868070414) is historical only and does not establish current coverage. The M25 5-second smoke and later workflow checks did not run in the two latest failures. Neither current run closes target-machine 30/180-second performance, Pyo or listening acceptance.

## Milestone ledger

Status terms:

- **Implemented** — source behaviour is present. Automated coverage is a separate claim and must be supported by tracked tests and a current successful run; as of 7 December 2026, the audited tree has no tracked test suite, so current automated coverage is unverified.
- **Implemented; sign-off open** — software is present, but optional-backend, target-hardware or human listening evidence is outstanding.
- **Partial** — a model or vertical slice exists, but the milestone's end-to-end integration/acceptance contract is not met.
- **Planned** — direction/specification only.
- **Research gate only** — implementation is intentionally withheld until a concrete use case and baseline pass the stated gate.

### Foundation: material, Score and composition (M3–M9)

| Milestone                                    | Status      | Delivered scope                                                                                                                                                                                                          |
| -------------------------------------------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **M3 — Break transformation and percussion** | Implemented | Transient detection, slice-based break transforms, stutter, dropout, reverse, gate, pitch/time operations, granular resynthesis and spectral freeze. Processing uses copies; original sample assets are not overwritten. |
| **M4 — Desktop instrument**                  | Implemented | Optional PySide6 Generator, Break Lab and Stem Mixer workspaces; waveform/spectrogram views; SoundDevice transport; background rendering.                                                                                |
| **M5 — Universal Score and MIDI**            | Implemented | Synthesizer-independent events, rational beat positions, tempo/meter maps, automation lanes, tuning references, Score JSON and optional Mido MIDI 1.0 import/export.                                                     |
| **M5.1 — Break integrity and sound palette** | Implemented | Four structured break grammars, transient-sliced imported breaks, coherent melodic timbre profiles, restrained automatic percussion and separate harmonic ambience.                                                      |
| **M6 — Searchable sample/stem library**      | Implemented | Local SQLite index, hashes, role/tags, audio descriptors, similarity search, collections and project genealogy. Audio remains in its original location.                                                                  |
| **M7 — Composition director and workbench**  | Implemented | Formal section trajectories; section-aware material; frozen-base, stem-only regeneration; Generator/Library desktop workflows.                                                                                           |
| **M8 — Long-form composition**               | Implemented | Structure presets and flow operations up to 180 seconds, pattern relationships, motif transformations and selectable synthesis architectures.                                                                            |
| **M9 — Restrained synthesis foundation**     | Implemented | Separate subtractive lead renderer, sparse transient/body/tail percussion, role-separated ambience and refined dependency/UI foundations.                                                                                |

### Processing and production (M10–M13)

| Milestone                       | Status                      | Delivered scope                                                                                                                                             |
| ------------------------------- | --------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **M10 — Offline FX Lab**        | Implemented                 | Optional lazy-loaded Pyo offline DSP: filters, saturation, delay, reverb and frequency shift; starter chains; dry/processed audition; `reawarp-fx` CLI.     |
| **M11 — Editable FX chains**    | Implemented                 | User-authored ordered serial chains, bounded stage controls/mixes, portable JSON save/load and CLI validation.                                              |
| **M12 — Role-aware FX routing** | Implemented; refined by M22 | Per-stem inserts and fixed shared SPACE/ECHO returns. Dry stems remain intact; returns are wet-only; routed exports can extend with effect tails.           |
| **M13 — Musical FX automation** | Implemented                 | Beat-based insert wet, per-stem send and return wet automation; hold/linear/smooth curves; tempo-synchronised delay divisions. Schema v1 remains supported. |

The production routing model is intentionally bounded: each role has a serial insert path and can feed two shared auxiliary returns; M24.5 adds only explicit one-way detector-to-target gain envelopes before the target insert. M24.6 is a separate offline DSP processor and is not wired into the routing graph. The production router is not an arbitrary routing graph or a live plug-in host.

### Reliability and Score-first rendering (M14–M17)

| Milestone                                      | Status                               | Delivered scope                                                                                                                                                                                                                                                                   |
| ---------------------------------------------- | ------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **M14 — Reliability and performance baseline** | Implemented baseline; sign-off open  | Signal diagnostics, deterministic regression suite, project export/reopen checks, benchmark harness and phase timings, Windows CI and grouped project-centred UI navigation. Target-Windows 30/180-second profiling and Pyo listening remain open.                                |
| **M15 — Composition Director 2.0**             | Implemented; listening sign-off open | Persistent motif identity and transformations, seven-role orchestration, phrase-boundary transitions, independent density/syncopation/instability/register/brightness/spatial controls.                                                                                           |
| **M16 — Score-driven render core**             | Implemented; completed by M17.5      | Shared beat/frame timeline, ScoreRenderer, typed AutomationControlBus, production voice callback contract and render provenance.                                                                                                                                                  |
| **M17 — Canonical Score-first pipeline**       | Implemented                          | M17.1 planner event emission; M17.2 production voice adapters; M17.3 sample triggers, hybrid layers and frame-domain break slices; M17.4 legacy FX automation adapter; M17.5 canonical Score planning before rendering. Project event dictionaries are compatibility projections. |

**Timing boundary:** Score supports richer tempo/meter timing than every high-level planner currently consumes. Texture and ambience remain whole-field passes rather than being forced into per-event semantics.

### Control, harmony and orchestration (M18–M20)

| Milestone                                             | Status                               | Delivered scope                                                                                                                                                                                                                                                                              |
| ----------------------------------------------------- | ------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **M18 — Musical automation and control performance**  | Implemented; listening sign-off open | Typed targets with units/ranges; global/section/role/event scopes; deterministic LFO, envelope, stepped, random-walk and phrase-curve sources; modulation; render-time role/event shaping; supported ADSR/vibrato/spectral/spatial controls; fixed-router integration; Score Control editor. |
| **M19 — Harmonic context and voice-leading**          | Implemented; listening sign-off open | Optional pitch fields, tuning-aware sonorities and transforms, deterministic sequence-level voice-leading with inspectable cost terms, six independent bass grammars and loss-aware MIDI 1.0 interchange. No mandatory functional-harmony model is imposed.                                  |
| **M20 — Perceptual orchestration and phrase grammar** | Implemented; listening sign-off open | Score-persisted asymmetric phrase spans, independently phased cycles, role-pair grammars, foreground/midground/background/absence, hand-offs, mutation permissions and heuristic conflict warnings. Compiles from M15 director decisions.                                                    |

M18's render-time density, syncopation and articulation do not silently rewrite the canonical symbolic Score or re-run the upstream stochastic planner. A future planner-regeneration interface would require explicit provenance semantics.

### Sound objects, mixing, variation and durability (M21–M26)

| Milestone                                                 | Status                                                                                                                   | Delivered scope                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| --------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **M21 — Sound-object and hybrid instrument architecture** | Implemented; sign-off open                                                                                               | Versioned sound-object patches with separate source/processing identity, frame-exact transient/body/tail layers, hybrid renderer, modal/additive voices, typed Score controls, non-destructive resampling and SQLite patch/variant lineage. An editor-facing model exists; a full graphical patch editor is not claimed.                                                                                                                                                                                                                                                              |
| **M22 — Mixer and routing quality**                       | Implemented; Pyo listening open                                                                                          | Role-aware defaults, routing schema v4 with v1–v3 migration and optional one-way sidechain envelope routes, four send taps, fader/pan/mute/solo semantics, wet-only returns, meters, tail/headroom reporting, stage audition, matched-level copies and cancellable background routing/cache.                                                                                                                                                                                                                                                                                          |
| **M23 — Variation browser and critical listening**        | Implemented; listening remains human-led                                                                                 | Deterministic candidate batches, frozen bases, blind matched A/B, difference waveform/spectrogram, listening sets, notes, keep/discard/promote/branch/restore, nested project persistence and SQLite ancestry.                                                                                                                                                                                                                                                                                                                                                                        |
| **M24 — Advanced DSP and dynamics**                       | M24.1–M24.4 reference modules; M24.5 offline sidechain routing and M24.6 standalone FDN implemented; M24.7 research gate | M24.5 is a bounded routing feature and M24.6 is an opt-in offline DSP processor. Neither introduces a general processor graph or default effect insert.                                                                                                                                                                                                                                                                                                                                                                                                                               |
| **M25 — Performance, portability and project durability** | Implemented; long target benchmark open                                                                                  | Manifest v1, source-asset copy/reference policy, file inventory and SHA-256 audit, compatibility fixtures, background archive service, detailed Score/voice timings and cooperative cancellation.                                                                                                                                                                                                                                                                                                                                                                                     |
| **M26 — Connected project FX and delivery export**        | Implemented; Windows/Pyo and human listening sign-off remain separate                                                    | FX Lab loads active project channels and can assign custom serial chains as per-stem inserts. Stem Mixer pre-renders channel inserts/SPACE/ECHO returns, generates deterministic role-aware FX alternatives and reuses the completed routing snapshot for audition and master render. Desktop Delivery Export automatically completes FX rendering, then writes a normal folder containing README.md, routed master.wav, original aligned dry stems/ and combined/per-voice MIDI. It does not copy source samples, create a ZIP, or claim to be a restorable Reawarp project archive. |

#### M24 module ledger

| Module                                                   | Status                                                                      | Scope                                                                                                                                                                                                                                                                 |
| -------------------------------------------------------- | --------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **M24.1 — Convolution and designed IR instruments**      | NumPy reference + regression/CI coverage implemented; audition/profile open | Partitioned overlap-add FIR, designed modal IR, hashed portable archive, tail/headroom reports and audition generator.                                                                                                                                                |
| **M24.2 — Spectral delay**                               | NumPy reference + regression/CI coverage implemented; audition/profile open | Frequency-region delay, bounded repeat feedback, attack-aware repeats and capped tails.                                                                                                                                                                               |
| **M24.3 — Cross-synthesis and frequency transformation** | NumPy reference + regression/CI coverage implemented; audition/profile open | Ring modulation, fixed-Hz frequency shift, spectral-envelope transfer and band vocoder.                                                                                                                                                                               |
| **M24.4 — Oversampled nonlinear processing**             | NumPy reference + regression/CI coverage implemented; audition/profile open | Five transfer curves and 1x/2x/4x/8x Kaiser-sinc oversampling. Aliasing is reduced, not eliminated.                                                                                                                                                                   |
| **M24.5 — Sidechain and envelope routing**               | Core implementation delivered; listening/profile open                       | Offline linked-channel peak/RMS detection, threshold/ratio, capped reduction, attack/release envelope smoothing, hysteresis and one-way cross-stem gain control. Schema v4, v1–v3 migration, UI authoring, mute/solo semantics and deterministic regression coverage. |

| **M24.6 — Feedback networks** | Core implementation delivered; listening/profile open | Fixed four-line Hadamard FDN, orthogonal matrix, feedback operator norm ≤0.98, distinct delay lines, threshold-based decay estimate, hard tail cap, bounded ring memory, reset/panic/cancel API and complete-render peak guard. Standalone/offline only; not integrated into M22 routing. |
| **M24.7 — Optional parallel processing branches** | Research gate only | Only if a demonstrated use case cannot be expressed by serial inserts and shared returns. |

M26's project-aware FX variations change routing/effect settings, not source events or the composition seed. Generated alternatives remain deterministic for the same project context and variation seed. Current role protection keeps kick/sub paths dry. Actual Pyo sound and musical acceptance still require listening; a render/cache smoke cannot judge the artistic result.

## Current architecture contracts

### Determinism and audio ownership

- Derive random streams from stable names and explicit seeds; do not use Python's process-randomised `hash()` for musical decisions.
- Stem regeneration must preserve unrelated sources; imported samples, dry stems and frozen variation bases are read-only.
- Render offline. The audio callback plays completed buffers and does not run synthesis, disk, GUI or FX processing.
- Use float32 internal buffers; frame alignment, tail extension, peak/headroom and channel layout are explicit.
- Diagnostics are evidence for listening, not artistic quality scores.

### Score and control

- Rational beat positions remain exact until frame resolution.
- Score is canonical for event-backed production; compatibility event dictionaries are not a second scheduler.
- MIDI 1.0 is an interchange layer with semitone/tick limitations. Reawarp Score retains exact pitch/event context in its own metadata.
- Automation target units, ranges, scopes, interpolation and destination identity are explicit.
- Whole-field texture/ambience remain specialist passes until they have valid event-level semantics.

### Effects and playback

- Pyo is optional and lazy-loaded. The FX Lab can audition a standalone file or an active project's dry stem; a custom chain can be assigned to that stem in Stem Mixer.
- Stem Mixer pre-render uses a cancellable background worker and reuses the rendered result for channel/master preview and export. If Pyo is unavailable, it reports the failure and retains dry source material rather than claiming a processed result.
- M22 routing v4 keeps per-stem serial inserts and wet-only SPACE/ECHO returns, with M24.5's bounded one-way detector-to-target gain routes. It is not an arbitrary routing graph or a live plug-in host.
- M24.1–M24.4 remain separate reference modules; M24.5 is an explicit offline routing feature; M24.6 is a standalone offline FDN processor; M24.7 parallel processing remains a separate research gate.

### Project portability and schemas

Project archives include application/render provenance, generation configuration, Score, events, source dependencies and a SHA-256 file inventory.

- Asset policy `copy` embeds referenced samples under `assets/` by default. `reference` retains external paths and hashes; those sources must remain accessible.
- Missing or changed assets are reported; Reawarp does not silently substitute another sample.
- Existing project v1 exports without a manifest remain loadable. Unknown manifest versions require explicit migration.
- Hash identity of an archived artifact is distinct from a regenerated render; cross-platform bit-identical output is not promised.

| Data                | Schema | Compatibility                                                   |
| ------------------- | -----: | --------------------------------------------------------------- |
| Project export      |      1 | Existing v1 projects remain readable                            |
| Project manifest    |      1 | Validated; unsupported versions fail explicitly                 |
| Events              |      1 | Existing v1 event data supported                                |
| Score               |      1 | Existing v1 Score data supported                                |
| FX routing          |      4 | v1/v2/v3 migrate in memory; missing sidechains default to empty |
| FX automation       |      1 | M13 schema remains supported                                    |
| Sound Object        |      1 | Strict version/range validation                                 |
| Variation candidate |      1 | Legacy records default to v1                                    |

The M25 compatibility fixture is `tests/fixtures/m25/legacy_contracts_v1.json`.

## Validation and remaining acceptance work

CI currently targets Ubuntu/Python 3.10–3.12 and Windows/Python 3.11. It runs the pytest suite, package compilation, CLI/library smoke checks, IRO catalog checks, role-aware routing, M24.5 sidechain contracts, M24.1–M24.4 DSP reference smokes, M24.6 feedback stability/decay smoke and M25 5-second 48 kHz archive/reopen smoke.

**Still required:**

1. Run 30-second and 180-second 48 kHz generation/export/reopen on the target Windows machine; record hardware, Python/NumPy/SciPy versions, render time, real-time factor and peak memory. Choose explicit budgets before declaring a budget-gated sign-off:

   ```powershell
   python scripts/benchmark_m25.py --durations 30 180 --sample-rate 48000 --output output/m25-target-windows.json
   ```

   The benchmark now supports optional `--max-rss-gb` and `--max-wall-seconds` limits for explicit pass/fail budget checks. `--max-rss-gb` compares process peak resident memory (Windows peak working set via PSAPI); `--max-wall-seconds` applies to each duration's full generation/export/reopen round trip. Without limits, the script records measurements without inventing a pass/fail budget. This closes the tooling gap, not the shared M14/M25 target-machine acceptance gap.

2. Install `.[pyo]` on the target Windows setup and audition M22/M26 role inserts, sends, returns, complete mixes and export renders at matched level, in mono and at low monitoring level.
3. Complete human listening acceptance for M15, M18–M24 and M28–M33. Prioritise M24.1–M24.6 matched-level processor comparisons, M24.5/6 real-material use, M28 phrase identity, M29 figure/ground, M30 transitions/endings, M31 object layers, M32 contextual checks and M33 dry-print suitability. CI does not certify musical identity, masking, negative space or taste.
4. Close the M24.5/M24.6 target-Windows 30/180-second DSP profile and listening records; the most recent CI smoke is not a substitute.
5. Complete the scoped M28/M29/M31/M32 integrations listed in [the 26 November re-audit](ROADMAP_REAUDIT_2026_11_26.md). Keep M24.7 and M34 as research gates until their evidence requirements pass.

## Engineering principles for future work

- Profile before optimising; avoid speculative GPU/native rewrites and unbounded caches.
- Keep native backends optional and lazy-loaded; review wheels, runtime and redistribution licences.
- Separate source identity from processing identity.
- Prefer explicit schemas and small service boundaries over moving all UI state at once.
- Do not silently normalise sources, substitute missing files or coerce unknown schemas.
- Use objective metrics to inform listening, never as an artistic ranking.

## Documentation that remains separate

The following documents are maintained separately from this delivered-milestone ledger:

- [Implementation notes](IMPLEMENTATION_NOTES.md) — architecture and engineering conventions.
- [M27–M34 development roadmap](ROADMAP_M27_M34.md) — detailed forward milestone specifications and implementation handoff for agents.
- [M24.7 parallel branches gate](M24_7_PARALLEL_BRANCHES.md) — current FX expressiveness audit and evidence required before implementation.
- [Roadmap re-audit · 26 November 2026](ROADMAP_REAUDIT_2026_11_26.md) — remaining software gaps, research gates and human/target-machine acceptance work.
- [M27 Artistic Intent and Mutation Contracts](M27_ARTISTIC_INTENT.md) — Generator workflow, source identity, mutation permissions and project provenance.
- [Dependency ecosystem](DEPENDENCY_ECOSYSTEM.md) — dependencies, platform constraints and licences.
- [Sample banks and hybrid composition](SAMPLE_BANKS_HYBRID_COMPOSITION.md) — source selection and hybrid percussion.
- [IRO integration](IRO_INTEGRATION.md) — shared manifests, source identity and missing-asset policy.
- [IDM field guide](guides/IDM_Field_Guide_for_Composers_Producers_and_Programmers.md).
- [Composition atlas](guides/IDM_Composition_Atlas_Patterns_Phrases_and_Track_Structures.md).
- [Sound-design architecture](guides/IDM_Sound_Design_Synthesis_and_Hybrid_Sound_Architecture.md).
- [Advanced composition appendix](guides/IDM_Advanced_Composition_and_Generation_Appendix.md).

The completed milestone history remains consolidated in this document. Future M27–M34 specifications are maintained in the dedicated roadmap so agents can work from a focused implementation brief.

---

**M37 progress (9 December 2026):** Initial deterministic material-intelligence slice added on `strategy/intelligent-creative-lab`: audio analysis records now carry extractor/schema/config/source-hash provenance; old rows without matching provenance are re-analysed; descriptor-similarity results expose per-dimension retrieval evidence and explicitly state that proximity is not artistic quality. `tests/test_m37_material_intelligence.py` adds cache reuse, extractor-version invalidation, legacy-cache migration and retrieval-evidence regressions. M37 remains in progress pending the Windows/Linux CI matrix and broader sample-library coverage; local semantic embeddings remain deferred until evaluated against this baseline.

## Strategic extension — M35–M42 (proposed)

The M27–M34 milestone family remains the record of the current composition, orchestration, sound-object, listening and arrangement work. The next product direction is a staged evolution toward an **intelligent creative laboratory**, while preserving the canonical Score-first audio engine and the IDM principles in the four governing guides.

The M35–M42 strategy is proposed, not implemented. Its order is deliberate:

1. **M35 — Baseline reconciliation and acceptance closure:** audit the latest code and tests, resolve status drift (including the M27 implementation discrepancy), and honestly close or schedule current Windows/listening acceptance.
2. **M36 — Creative Proposal Kernel:** establish typed proposals, validation, preview, explicit human approval, candidate execution, provenance and rollback. Start rule-based; do not begin with an autonomous agent.
3. **M37 — Material Intelligence:** improve deterministic descriptors and add optional local semantic retrieval with model/version provenance.
4. **M38 — Hierarchical Creative Director:** extend identity-aware and permissioned development across event, phrase and section scales.
5. **M39 — Experiment Memory:** connect candidates, contextual A/B, subtraction/invariance tests and human decisions into retrievable creative history.
6. **M40 — Audiovisual vertical slice:** add a narrow scene/mapping adapter while leaving the Score and audio renderer untouched.
7. **M41 — Interactive runtime adapter:** only for a selected installation/game/performance target, separate from offline authoring.
8. **M42 — Multimodal research gate:** advance learned generation/adaptation only where a concrete problem, baseline, license and human evaluation justify it.

**Gate:** M36–M39 must prove a useful audio-only proposal-to-audition-to-decision loop before M40 begins. M41 and M42 remain research/deployment gates, not committed feature promises.

See [M35–M42 strategic roadmap](strategy/ROADMAP_M35_M42.md), [intelligent creative laboratory vision](strategy/INTELLIGENT_CREATIVE_LAB_VISION.md), [intelligence architecture](strategy/INTELLIGENCE_ARCHITECTURE.md) and [development prompts](../docs/prompts/README.md).

## M35 acceptance update — 18 December 2026

**Strategy branch head:** `42c02d0c7844cc81b1b6064c943db714b3ca9225`  
**Status:** automated baseline recovery and configured CI matrix passed; target-machine and human-listening acceptance remain open.

The earlier 14 December workflow failures are superseded by two successful workflows on the current strategy head:

- [Push workflow #50196329503](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50196329503)
- [PR workflow #50196337687](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50196337687)

Both report successful Linux Python 3.10, 3.11, 3.12 and 3.14 jobs plus Windows regression. The completed sequence includes non-zero pytest regression, package compilation, IRO catalog/phrase-grammar validation, short generation, M24.1–M24.4 and M24.6 benchmark/listening artifact runners, M25 archive/manifest/export/reopen checks, routing and CLI/desktop smoke checks. Windows additionally completed the bundled/IRO material-library benchmark and M25 48 kHz archive/export/reopen smoke.

This closes the previously documented **test collection and CI runner recovery** gate. Do not claim full M35 closure: the configured CI includes a short M25 fixture, not the required target-Windows 30/180-second profiling; CI also does not substitute for Pyo audition, M24.5/M24.6 real-material listening, or the outstanding M27–M34 musical acceptance sessions.

The 14 December failing run #49420643061 collected 276 tests (275 passed, one stale workspace-count assertion failed). Subsequent commits corrected the test expectation and the 18 December current-head matrix passed. Its Qt worker teardown log contained `Signal source has been deleted` warnings during test shutdown; these are not reported as a current failing test, but worker/signal lifetime should remain a tracked desktop reliability audit item rather than silently ignored.

### Remaining M35 acceptance tasks

1. Run `scripts/benchmark_m25.py --durations 30 180 --sample-rate 48000` on the actual target Windows system; record hardware/software versions, render time, real-time factor, peak memory and agreed budgets.
2. Benchmark M24.5/M24.6 30/180-second workloads on target Windows and record bounded memory/CPU/tail behaviour.
3. Perform matched-level Pyo listening for M22/M26 routes and exports.
4. Record human listening reviews for M15, M18–M24 and M28–M33, prioritising phrase identity, attention/figure-ground, transitions/endings, sound-object layering, critical-listening usefulness and print suitability.
5. Reconcile the detailed M27–M34 source/consumer/test/human-acceptance matrix against the current branch head.
6. Audit the Qt worker teardown warnings under repeatable open/close/cancel scenarios; preserve ownership of worker and signal objects until completion and avoid callbacks into deleted widgets.

## Philosophy alignment — THE UNFIXED (18 December 2026)

Reawarp's creative-intelligence direction now explicitly adopts THE UNFIXED as a methodological reference. This does not imply a gendered or androgynous music aesthetic.

- Keep creator-authored intent distinct from computed descriptors, listener perception and model inference.
- Model material identity separately from its current sound realisation, role and presentation.
- Treat neutrality as plural; do not assume a midpoint or default balanced style.
- Permit clear/stable identity, ambiguity, fluidity, asymmetry, contrast, repetition and intentional identity-breaking as authored directions.
- Preserve uncertainty, contextual limitations and conflicting observations.
- Never infer the creator's personal identity or treat listener consensus as proof of intent.
- Keep creative memory project-scoped and creator-controlled.

The detailed principles and implications are recorded in [the Intelligent Creative Laboratory vision](strategy/INTELLIGENT_CREATIVE_LAB_VISION.md), [intelligence architecture](strategy/INTELLIGENCE_ARCHITECTURE.md) and [M35–M42 roadmap](strategy/ROADMAP_M35_M42.md).

## THE UNFIXED philosophy alignment

The governing relationship is documented in [UNFIXED_ALIGNMENT.md](strategy/UNFIXED_ALIGNMENT.md). In short: authored intent is distinct from perception; object identity is distinct from realisation; neutrality is not a midpoint; ambiguity is optional, not compulsory; uncertainty and disagreement are preserved; and the creator may explicitly author identity-breaking transformations. Reawarp must not infer personal identity from creative material.

The next strategic stages are M35-A1 reliability/target-system acceptance, M36-A2 authorship and identity contracts, M36-A3 persistent review, M37-A2 contextual retrieval, then M38–M40. See the updated strategic roadmap for acceptance criteria.

## M36-A2 progress — 18 December 2026

The first authored-context implementation is committed on the strategy branch. It introduces explicit intent, work-specific identity permissions, sound realisation, contextual observation, sourced interpretation and decision authorship contracts. Unknown, declined and not-applicable are distinct states. Identity changes are classified as changed, preserved, uncertain or explicitly broken; a change to a creator-marked invariant is rejected. See [M36 Proposal Kernel](strategy/M36_PROPOSAL_KERNEL.md) and [THE UNFIXED alignment](strategy/UNFIXED_ALIGNMENT.md).

**CI acceptance passed:** branch-head PR workflow [#50317799924](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50317799924) succeeded on 18 December 2026 across Windows and Linux Python 3.10/3.11/3.12/3.14; Python 3.12 reported 286 passed. M36-A3 remains responsible for complete project archive persistence—including rejected experiments—and user-facing inspect/export/delete controls.

## M36-A3 progress — project-scoped review persistence

The first M36-A3 service slice is implemented in `src/reawarp/composition/m36_reviews.py`. Reviews are stored in project metadata, not in a global user profile or the canonical Score. It supports approve/reject records, contextual notes, execution links, listing, export and explicit deletion. The project archive already serializes this metadata in `project.json`; regression tests now cover export/reopen and Score immutability. CI and user-facing Workbench integration remain open.

### M36-A3 persistence boundary

Full authored proposal context, approve/reject decisions and listening/review context have one canonical owner: `ReawarpProject.metadata["m36_review_log"]`. The Score retains only M28's structural phrase freeze/restore data. M36 execution returns detached provenance and does not duplicate human review history into Score metadata. This preserves Score fingerprint stability and makes per-review deletion meaningful.

### M36-A3 Phrase Workbench integration

The M36 review service is now connected to the existing Phrase Workbench. **FREEZE SELECTED** records explicit approval and executes the selected M28 candidate; **REJECT CANDIDATE** records rejection and rationale without changing the Score; **RESTORE BASE** appends a restoration event to the same approved review when an M36 lineage exists. The implementation reuses the current phrase candidate lifecycle and active project context. CI and desktop archive acceptance are pending.

## M36-A3 acceptance — 18 December 2026

M36-A3 is implemented and its configured CI gate passed on branch head 76e0ef89b6eb36b64ae06d6d2470e481a2172580 via [PR workflow #50323317442](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50323317442). Windows and Linux Python 3.10/3.11/3.12/3.14 each reported **293 passed**.

Delivered:

- Project-scoped approve/reject review persistence in ReawarpProject metadata under m36_review_log.
- Phrase Workbench approval, rejection and restore integration.
- Project Review History inspector with JSON export and explicit per-record deletion.
- Asynchronous full project archive export, with archive reopen coverage.
- Single-source provenance: the Score keeps M28 structural freeze/restore lineage; full M36 review data lives only in project metadata.
- Instance-local M37 analyzer/provenance/IRO providers, eliminating process-wide monkeypatch interference with background corpus indexing.

Manual desktop acceptance remains, along with M35-A1 target-Windows 30/180-second performance profiling and human listening. Next feature implementation: **M37-A2 — Contextual Material Retrieval UI**, using the deterministic descriptor baseline and exposing per-dimension evidence without treating similarity as identity or artistic quality.

## M35-A1 progress — desktop shutdown reliability

The first shutdown-safety slice is committed on `strategy/intelligent-creative-lab`. The Library auto-index timer is now owned by MainWindow and stopped during shutdown; the shutdown inventory covers all 17 MainWindow-owned cancellable worker slots, requests cancellation, drains the global thread pool, and only then releases worker references. The generator-preview worker is retained through the drain rather than cleared early.

`tests/test_worker_shutdown.py` covers timer shutdown, all worker slots, and cancellation of a real active phrase worker. Branch-head push workflow [#50325691797](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325691797) and PR workflow [#50325705715](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325705715) passed Windows and Linux Python 3.10/3.11/3.12/3.14; every job reported **298 passed**, with no Qt signal-deletion, cross-thread timer, fatal Python or segmentation-fault messages in the logs.

This is only the automated shutdown sub-gate. M35-A1 remains open for target-Windows 30/180-second M25 and M24.5/M24.6 profiling, Pyo audition, manual desktop lifecycle checks and M27–M34 human listening acceptance.

## M37-A2 progress — contextual retrieval evidence in Library

The existing Library now exposes source/index tags, source-manifest metadata, retrieval method and reference asset, descriptor similarity/distance, per-dimension differences, computed descriptors, decoder/resampler provenance and analysis provenance. The initial selected result now refreshes the evidence panel even when the ComboBox auto-selects its first item while signals are blocked; an empty result set clears stale evidence.

The new retrieval UI tests and the complete branch-head matrix passed in the same 18 December workflows above. This verifies the UI evidence slice, not all of M37. The current Windows corpus benchmark indexes every discovered playable file (94/94), but its 206 IRO manifest records have no corresponding WAV payloads in the GitHub-tracked sample tree. Treat those as manifest metadata-only/unavailable records, not as indexed playable material.

**Next material-intelligence slice: M37-A3 — Corpus Payload Availability and Integrity.** Report manifest-record count, playable payload availability, missing payloads, expected-hash coverage and index errors as separate dimensions. Keep metadata-only assets discoverable but unplayable, do not substitute another sample, and do not claim that IRO audio payloads were indexed when the files are absent. Confirm the intended release/local-pack distribution before changing the repository's `*.wav` ignore policy.

## M35-A1 / M37-A2 progress — 18 December 2026

The latest strategy head `3f4da4216786ce31afd64f0422c5888360f2f65d` passed [PR workflow #50325705715](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325705715) and [push workflow #50325691797](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325691797). Windows and Linux Python 3.10/3.11/3.12/3.14 each reported **298 passed**. Windows also completed the M37 bundled/IRO benchmark and M25 archive/export/reopen smoke. Its log contains no deleted-signal QRunnable teardown warning.

**M35-A1 worker lifecycle sub-gate:** the bundled sample index timer is MainWindow-owned and stopped on shutdown; all MainWindow-owned CancellableRenderWorkers are cancelled; queued work is cleared; active work is drained before receiver teardown; preview-worker ownership is retained until the pool has finished. New test coverage is in `tests/test_worker_shutdown.py`. Target-Windows 30/180-second resource profiles, Pyo listening and historical M27–M34 human listening are still open.

**M37-A2 Library evidence UI:** the existing Library now displays index tags/source metadata separately from computed descriptors and contextual retrieval evidence. Similarity results show their method, reference asset, distance and per-dimension differences, with the explicit limitation that descriptor proximity is not material identity, creator intent or artistic quality. Normal search does not fabricate similarity. New UI coverage is in `tests/test_m37_library_retrieval_ui.py`; the full suite includes 298 passing tests per configured environment.

The next feature milestone is M38 — Hierarchical Creative Director, but its M35 external acceptance dependencies remain a gate. Optional semantic embeddings remain research-only pending evaluation against the deterministic baseline.

### M37-A2 UI acceptance and Windows benchmark qualification

The Library evidence panel and its offscreen UI tests passed on branch head `3f4da4216786ce31afd64f0422c5888360f2f65d`: [PR workflow #50325705715](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325705715). Windows and Linux Python 3.10/3.11/3.12/3.14 each reported **298 passed**.

The hosted Windows benchmark artifact [#50325691797](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325691797) indexed **94/94 available bundled audio files**, with zero errors, at 31.82 assets/s; the temporary SQLite/WAL database was 3,407,056 bytes; five descriptor searches had 9.883 ms median and 11.123 ms p95. Source audio was not modified.

**IRO availability remains unresolved:** 206 IRO manifest payload paths were declared, but 0 were available/indexed and 206 were missing from the benchmark checkout's `samples/Iro` root. Manifest metadata is not treated as playable audio. Restore and verify the IRO payload packs before claiming IRO indexing or descriptor coverage. This is a source-data gap, not a failure indexing the 94 available bundled assets.

The UI labels tags as index metadata and does not infer that they were creator-authored. Computed audio descriptors and retrieval evidence are visibly separate; descriptor proximity is not identity, creator intent or artistic quality.

## M37-A3 — IRO payload availability and SHA-256 integrity reporting — 18 December 2026

**Status:** reporting, availability classification and expected-hash verification implemented and CI-verified. Actual IRO WAV payload supply in this checkout remains unresolved.

The sample-corpus index now distinguishes manifest records from unique payload paths, payloads present, payloads indexed, payloads missing, missing records with/without expected SHA-256, present-but-unindexed files, hash-verified files, hash mismatches, unhashed/unverified files and hash read errors. It computes expected-hash comparison against the actual WAV digest; mismatches or hash-read failures make the Windows benchmark exit non-zero. Metadata-only manifest records remain searchable as metadata but are not reported as playable/indexed audio. The Library completion summary and the benchmark JSON/console output expose the separate states.

**Branch-head verification:** [push workflow #50327832580](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50327832580) and [PR workflow #50327844149](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50327844149) both passed on commit `6f014f653381fdaf01f9660f12b59509382bbd0a). Windows and Linux Python 3.10, 3.11, 3.12 and 3.14 each reported **301 passed**. All five job logs were checked; no `Signal source has been deleted`, `QBasicTimer::stop`, fatal Python error or segmentation-fault messages appeared.

**Windows corpus artifact:** [downloaded from workflow #50327832580](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50327832580)

- 94/94 discovered playable audio files indexed; 0 indexing errors.
- 206 IRO manifest records / 206 unique payload paths.
- 0 IRO WAV payloads present or indexed in this checkout; all 206 paths are unavailable.
- 96 missing records declare an expected SHA-256; 110 do not.
- 0 present payloads to hash-verify, 0 mismatches, 0 hash read errors. This is not a hash-verified IRO corpus: it is an unavailable-payload corpus.
- Available audio indexing: 3.54 s / 26.52 files per second.
- Weighted descriptor similarity search median: 13.0 ms; p95: 14.1 ms.
- SQLite database plus WAL: 3,407,056 bytes.
- Windows working set after indexing: 107,626,496 bytes; after search: 109,879,296 bytes.

The repository has a global `*.wav` ignore rule. This may reflect intentionally local/release-distributed sample payloads; do not remove or weaken it without confirming the intended asset-distribution policy. No missing audio has been substituted and no WAV source has been modified.

### Remaining M37-A3 decisions

1. Establish which IRO WAV payloads are expected to be present in a clean Git checkout, supplied through a release archive, installed as an optional local pack, or generated locally.
2. Provide a documented, integrity-checked asset acquisition/install path for payloads expected by the application; preserve metadata-only discovery for records that intentionally have no bundled WAV.
3. Keep the current report distinction and fail on available-payload SHA mismatch. Do not report unavailable payloads as verified.
4. After payload distribution is resolved, rerun the full Windows corpus benchmark and validate at least one available, one missing-hashed, one missing-unhashed, one hash-matched and one hash-mismatched fixture (the regression suite already covers the latter categories with temporary files).

This checkpoint accepts the **measurement and reporting implementation**, not the absent IRO audio content as complete.

## M35-A1 — M25 long-run resource-budget tooling — 18 December 2026

The M25 benchmark now supports resource budgets without imposing universal hardware thresholds:

- `--max-rss-gb` optionally caps peak process resident memory across the run. On Windows the shared measurement helper uses `psapi.GetProcessMemoryInfo` / `PeakWorkingSetSize`; Linux/macOS continue to use `resource.getrusage`.
- `--max-wall-seconds` optionally caps each requested duration's complete generation → project export → archive reopen round trip.
- Reports now include generation and round-trip real-time factors, the configured budget values, a `budget_passed` result and explicit `budget_violations`.
- Without optional limits the benchmark remains measurement-only. If an RSS limit is requested but the platform cannot measure RSS, the budget fails closed rather than claiming success.

The budget helper and Windows memory-measurement contract are covered by `tests/test_m25_benchmark_budgets.py`.

**CI:** push workflow [#50329101113](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50329101113) passed on `83949f11aed0862e6f31b71e858efe7abdae7dce`. Windows and Linux Python 3.10/3.11/3.12/3.14 each reported **306 passed**. Windows also passed the 48 kHz M25 archive/export/reopen smoke; its 5-second fixture generated, exported and reopened seven stems (generation RTF 0.083; complete round-trip 0.71 s, RTF 0.143). This is CI smoke evidence, not the target-machine 30/180-second sign-off.

### Target-Windows M25 acceptance command

Run on the actual target device after agreeing limits appropriate to its hardware:

```powershell
python scripts/benchmark_m25.py --durations 30 180 --sample-rate 48000 --output output/m25-target-windows.json
```

Add `--max-rss-gb` and `--max-wall-seconds` once the memory and per-duration round-trip budgets have been agreed. The report records the actual environment, peak memory, generation/export/reopen times and RTF values. Keep the JSON report as the M14/M25 acceptance artifact.

**M35-A1 remains open:** this tooling and CI verification do not replace target-Windows 30/180-second results, M24.5/M24.6 long-run profiles, matched-level Pyo audition, manual close/cancel/restart/project-switch checks, or M27–M34 human listening acceptance.

## M35-A1 — M24.5 / M24.6 long-duration DSP profiling runners — 18 December 2026

The target-Windows profiling path now covers M25 archive durability, M24.5 sidechain routing and M24.6 feedback-network processing with a shared budget helper.

### M24.5 — sidechain envelope routing

Added `scripts/benchmark_m24_5_sidechain.py`:

- multi-duration synthetic kick detector and ambience target at a selectable sample rate;
- actual project FX routing path with one-way sidechain gain control;
- validates that the kick detector source remains unchanged, the target ambience is reduced, all outputs remain finite and source stems are not mutated;
- records peak RSS, processing wall time, real-time factor, maximum reduction and route parameters;
- optional `--max-rss-gb` and per-duration `--max-wall-seconds` limits.

### M24.6 — bounded feedback delay network

Upgraded `scripts/benchmark_m24_6_feedback_network.py`:

- accepts multiple durations in one run;
- configurable `--max-tail-seconds` (the benchmark default remains 0.15 seconds to retain the short CI smoke profile; use 6 seconds to exercise the processor's normal maximum-tail budget);
- checks finite output, feedback gain bound and stability margin;
- records peak RSS, processing time/RTF, output length and tail diagnostics;
- supports the same optional RSS and per-duration processing-time budgets.

The shared `resource_budget_violations` helper now lives in `scripts/_common.py` and is also used by M25.

### Verification

- Push workflow [#50330686614](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50330686614) — success.
- PR workflow [#50330696854](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50330696854) — success.
- Both verify commit `3daea8e16d0d91c9349bd930a6fc0e4ca27e0634`.
- Windows and Linux Python 3.10, 3.11, 3.12 and 3.14 each report **310 passed**.
- No Qt deleted-signal, cross-thread timer, fatal Python or segmentation-fault diagnostics were present in the five push job logs.

### Target-Windows commands

Run on the actual target device:

```powershell
python scripts/benchmark_m24_5_sidechain.py --durations 30 180 --sample-rate 48000 --output output/m24-5-target-windows.json
python scripts/benchmark_m24_6_feedback_network.py --durations 30 180 --sample-rate 48000 --max-tail-seconds 6 --output output/m24-6-target-windows.json
```

Once target-device limits are agreed, append `--max-rss-gb` and `--max-wall-seconds` to each command. These scripts record measurements without asserting a universal performance threshold when limits are omitted. Keep both JSON files as the M24.5/M24.6 target-machine evidence.

**Acceptance remains open:** CI exercises short benchmark fixtures and deterministic DSP contracts, not target-Windows 30/180-second performance or artistic listening. M35-A1 still requires those target runs, matched-level Pyo audition for M22/M26, manual desktop lifecycle checks and M27–M34 human listening acceptance.

## M24.5 / M24.6 profiling runner CI integration — 18 December 2026

The short M24.5 and M24.6 benchmark commands are now part of the standard smoke workflow, including explicit Windows 48 kHz runs. The M24.6 legacy singular `--duration` CLI option remains supported and is covered by a JSON-report regression test.

**Current branch-head CI:** [push #50331491336](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50331491336) and [PR #50331495968](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50331495968) both passed on `1afc422b4c2f0adf59ba6cad4e32544f6f4e88b3`. All five jobs (Windows and Python 3.10/3.11/3.12/3.14) report **311 passed**. The M24.5 and M24.6 commands passed on all four Linux interpreters; both passed in the Windows regression job at 48 kHz. The synthetic M24.5 route reports 11.98 dB maximum ducking in the short fixture; M24.6 short smoke respects the 0.15-second tail cap. These are deterministic path/contract checks, not musical acceptance.

### M37 IRO availability wording

The dedicated Library **IRO manifest browser** can search manifest records even when WAV payloads are missing. It labels those entries `INDEX ONLY · WAV MISSING`, displays pack/family/articulation metadata, provides no preview or audio descriptors, and refuses send-to-Generator. They are not entries in the descriptor-based `SampleLibrary.search()` until a playable WAV is available and indexed. The 206 metadata-only records reported by the Windows corpus benchmark are therefore discoverable in the IRO manifest browser, but are not playable or descriptor-indexed.

The M37-A3 benchmark's manifest/payload/hash counts remain separate from the descriptor-search corpus. No missing audio is substituted.

## M37-A3 — metadata-only IRO browser behavior regression — 18 December 2026

The dedicated IRO manifest browser now has a regression that proves a missing WAV stays discoverable without becoming a playable or importable sample. The fixture uses a missing path with retained pack/family/articulation, seed and source-feature metadata. It asserts:

- the record remains visible with `INDEX ONLY · WAV MISSING`;
- selecting it reports `WAV MISSING` and presents `IRO MANIFEST METADATA ONLY` evidence;
- the preview is cleared rather than reading/substituting another audio file;
- sending it to the Generator emits no `sampleSelected` event and reports that the record is metadata-only;
- no WAV is created at the missing path.

**CI:** [push #50332552603](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50332552603) and [PR #50332565205](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50332565205) passed on `546ae845ac62420ff4f5f832679978a7b7302ae4`. Windows and Linux Python 3.10, 3.11, 3.12 and 3.14 each report **312 passed**. The same five jobs also completed their M24.5/M24.6 CLI smoke paths; no Qt deleted-signal, cross-thread timer, fatal Python or segmentation-fault diagnostics were found.

This verifies the **metadata discovery vs playable material boundary**. It does not resolve the underlying distribution of the absent 206 IRO WAV payloads; the benchmark still reports them as unavailable and the descriptor Library still only indexes actual audio files.

## M37-A3 — local IRO payload installation path

Added [IRO payload distribution](IRO_PAYLOAD_DISTRIBUTION.md) and `scripts/install_iro_assets.py`. The utility is dry-run by default and installs only from an explicit local source root. It preserves the manifest's pack-relative paths, verifies expected SHA-256 values where available, labels copies without manifest hashes as unverified, refuses hash mismatches and conflicting destinations, rejects path escapes, and never downloads or overwrites a file. Six installer regressions cover dry-run, verified/unverified copy, hash mismatch, destination conflict, idempotency and traversal protection.

The full push matrix on commit `fc2eb971300612b4db55d47ab0adcda587bfc305` passed Windows and Linux Python 3.10/3.11/3.12/3.14; the Windows and Python 3.11 regression jobs each reported **318 passed**. The matching PR workflow was still running at the time of this checkpoint.

## M35-A1 / M24.5 — matched-level sidechain listening pair — 18 December 2026

Added `scripts/render_m24_5_listening_example.py` to produce a human-audition A/B pair from the same deterministic kick and ambience source stems:

- `m24_5_dry_reference.wav` — unprocessed kick + ambience.
- `m24_5_sidechain_rms_matched.wav` — same mix with the kick detector ducking the ambience target.
- `m24_5_listening_report.json` — route settings, gain match, RMS/peak values and processing metadata.

The processed mix is RMS-matched to the reference. A single common safety gain is then applied to both files if needed; the tool does not independently peak-normalise or limit the two variants. It confirms frame alignment, finite samples and the configured peak ceiling. This is a deterministic synthetic listening fixture for M24.5's one-way sidechain path, not a replacement for listening to project material or Pyo audition.

### Verified Windows artifact

[Workflow #50334883552](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50334883552) produced [the matched-level WAV/report artifact](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50334883552/artifacts/17243182548).

Measured from the downloaded 48 kHz, 24-bit PCM WAVs:

- 2.8 seconds, stereo, 134,400 frames per file.
- Dry-reference RMS: 0.0933252542.
- Sidechain RMS: 0.0933252556.
- Exported RMS delta: approximately **0.00000014 dB**.
- Dry peak: 0.801951; processed peak: 0.784495.
- Peak ceiling: 0.98; shared safety gain: 1.0 (no extra gain reduction required).
- Sidechain maximum reduction: 11.9796 dB; mean reduction: 3.6370 dB; detector active fraction: 8.79%.

**Verification:** push [#50334883552](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50334883552) and PR [#50334898687](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50334898687) passed on `bdccf611f564d711c61dfec8f363d1e163fdbffb`. All five jobs (Windows and Linux Python 3.10/3.11/3.12/3.14) report **321 passed**. All four Linux jobs rendered the pair at 22.05 kHz; Windows rendered and uploaded the 48 kHz pair. No Qt deleted-signal, cross-thread timer, fatal Python or segmentation-fault diagnostics appeared in the job logs.

**Acceptance boundary:** this closes the matched-level render/export reproducibility sub-gate. It does not certify the sidechain's artistic suitability; listen to the two WAVs and record a human decision. M35-A1 still requires target-Windows 30/180-second profiles, matched-level Pyo M22/M26 audition, manual worker lifecycle checks and M27–M34 human listening acceptance.

## M35-A1 — shared matched-level DSP listening artifacts for M24.5/M24.6 — 18 December 2026

Extracted `match_rms_pair()` into `scripts/_common.py` and applied the same A/B matching contract to M24.5 and M24.6:

- aligns different-length outputs by zero-padding the shorter reference, preserving tails;
- matches the processed output's RMS to the reference;
- applies only one additional common peak-safety gain to both files when required;
- records pre/post RMS, processed match gain, common safety gain, peaks, ceiling and frame count;
- rejects silent or non-finite inputs rather than manufacturing a misleading match.

M24.5 keeps its 2.8-second kick/ambience reference and sidechain mix. M24.6 keeps the full feedback output and its tail, with the dry reference padded to the same output duration.

**Windows artifacts from current CI:**

- [M24.5 A/B listening pair](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50335823260/artifacts/17242728963)
- [M24.6 A/B listening pair](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50335823260/artifacts/17242694027)

**Exported WAV verification:**

| Measurement                   | M24.5 sidechain |  M24.6 feedback |
| ----------------------------- | --------------: | --------------: |
| Sample rate                   |          48 kHz |          48 kHz |
| Duration                      |         2.800 s |        4.0238 s |
| Channels                      |          Stereo |            Mono |
| Reference RMS                 |    0.0933252542 |    0.1736466897 |
| Processed RMS                 |    0.0933252556 |    0.1736466899 |
| RMS delta after 24-bit export |  ~0.00000014 dB | ~0.000000013 dB |
| Reference peak                |        0.801951 |        0.529997 |
| Processed peak                |        0.784495 |        0.511178 |
| Peak ceiling                  |            0.98 |            0.98 |

M24.5's synthetic kick-to-ambience route produces 11.9796 dB maximum and 3.6370 dB mean reduction. M24.6 retains the full **1.2238-second** feedback tail without truncation, with feedback gain 0.72 and stability margin 0.28.

**CI:** push [#50335823260](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50335823260) and PR [#50335837599](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50335837599) passed on `60333bb92b1fae65a3fa191cd24425b49fc02fc7`. All five jobs (Windows and Linux Python 3.10/3.11/3.12/3.14) report **325 passed**. Both renderers and both Windows artifacts succeeded. No Qt deleted-signal, cross-thread timer, fatal Python or segmentation-fault diagnostics appeared.

**Acceptance boundary:** these are reproducible synthetic A/B fixtures. Their mathematical level match is verified; their artistic suitability is not. Human listening of both pairs and a representative project remains open. M35-A1 still requires target-Windows 30/180-second M24.5/M24.6/M25 profiles, matched-level Pyo M22/M26 audition, manual worker lifecycle checks and the M27–M34 listening matrix.

## M35-A1 / M22 / M26 — opt-in real-Pyo project audition tool — 18 December 2026

Added `scripts/render_m22_m26_pyo_audition.py` and [the audition instructions](M22_M26_PYO_AUDITION.md).

The command is intentionally opt-in and requires `python -m pip install -e ".[pyo]"`. It preflights both Pyo and SoundFile before loading the project; it does not silently fall back to the NumPy DSP reference. It loads an exported Reawarp project, reads its saved `fx_routing.json` and optional `fx_automation.json`, and calls the existing `render_fx_routing()` path that uses Pyo for serial inserts and wet auxiliary returns.

It refuses to run if no non-bypassed Pyo insert or wet SPACE/ECHO return is enabled. The output bundle includes:

- dry reference master retaining project gain/pan/mute/solo while bypassing inserts, sends, returns and sidechains;
- actual Pyo-routed master, RMS-matched to the dry control with a common safety gain;
- dry and processed stems, Pyo SPACE/ECHO returns;
- `fx_routing_used.json` and optional `fx_automation_used.json` snapshots;
- `m22_m26_pyo_audition_report.json` containing Pyo/SoundFile versions, route source, active Pyo paths, render meters/tails and match results.

Tests verify the route selection, Pyo renderer invocation point, source immutability, bundle and refusal when no Pyo path is enabled. The Pyo function is replaced by an explicitly named deterministic stand-in in those tests; they validate the application contract, not actual Pyo DSP quality.

**CI:** push [#50338144876](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50338144876) and PR [#50338152559](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50338152559) passed on `d8340b9397071edc02c9271c5caa0c0fb1a7f556`. Windows and Linux Python 3.10/3.11/3.12/3.14 each report **328 passed**, with no Qt deleted-signal, cross-thread timer, fatal Python or segmentation-fault diagnostics. This is portable contract coverage; the default workflow does not install Pyo.

**Human/backend acceptance remains open.** Run the command on the target Windows machine with `.[pyo]` installed, inspect the Pyo version and report, listen to dry/Pyo masters at matched level, and record a human keep/revise/reject decision for M22/M26. M35-A1 also still requires target-Windows 30/180-second M24.5/M24.6/M25 profiles, manual worker lifecycle checks and the M27–M34 listening matrix.


## M48-A1 — project-scoped Creative Work Graph — 27 December 2026

Implemented the first Creative Work Graph foundation in `src/reawarp/creative_work_graph.py`.

- Typed nodes reference existing work, material, transformation, candidate, context, decision and artifact records.
- Directed edges preserve relation type and optional evidence.
- Stable SHA-256-derived node/edge IDs make identical inserts idempotent.
- The graph lives in `ReawarpProject.metadata["creative_work_graph"]`; it does not copy Score events, audio, patches or other canonical payloads.
- Reads return detached records; invalid schema, duplicate identity conflicts, malformed JSON, self-links and dangling edges are rejected.
- Focused tests cover project archive round-trip and Score invariance.

**Verification:** implementation and regression tests have been pushed; current branch CI is running. Broad creative-workflow acceptance remains deferred to the post-milestone phase.

## M50-A1 — searchable workspace navigation — 27 December 2026

The existing PySide6 workspace shell now has a clearable sidebar search field. Filtering is case-insensitive, searches workspace names and their help descriptions, hides empty groups, expands matching groups and preserves the original page indices and instances. The HIRO workspace introduction was shortened to remove repeated workflow explanation.

The implementation retains the existing `WorkspaceNavigator`, `MainWindow` stack, theme and signal/slot architecture. VibeGUI is treated as a reference for declarative organization only; no UI toolkit migration or new runtime dependency is introduced.

**Verification:** focused navigation tests and the branch CI run are pending. This is the first incremental UI cleanup, not the completion of the wider M50 redesign.


## M49-A1 — cross-workspace creative context retrieval — 27 December 2026

Added `CreativeContextService` over the M48 project graph:

- deterministic lexical search over node labels, typed references and lightweight metadata;
- optional node-kind and reference-type filters with bounded result count;
- directed neighborhood retrieval with incoming/outgoing/both traversal, depth capped at three and a node limit;
- optional relationship-type filtering;
- detached read results; no project mutation, hidden relevance score, embedding model or cloud index.

The service retrieves graph references only; each workspace's canonical domain model remains authoritative.

**Verification:** test-first red confirmed the missing service module. The initial M49 implementation commit is pending CI; broader cross-workspace workflow acceptance remains deferred.


## M48 / M49 / M50 implementation verification — 27 December 2026

The first implementation slices are complete; this is implementation/regression evidence, not final human creative acceptance.

- **M48-A1 Creative Work Graph:** commit `51b7c036`, workflow [#52109847637](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/52109847637) passed on Windows and Linux Python 3.10, 3.11, 3.12 and 3.14. Each job reported **365 passed**; package compile step passed.
- **M49-A1 Context Retrieval:** commit `3d9ea052`, workflow [#52110186199](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/52110186199) passed on the same five environments. Each job reported **369 passed**; package compile step passed.
- **M50-A1 Searchable Navigation + HIRO copy cleanup:** included in the M48 verification commit; navigation filtering and the existing workspace stack passed the same five-environment regression matrix.
- **M50-A2 Library progressive disclosure:** commit `1e2b6d28`, workflow [#52110376367](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/52110376367) passed on Windows and Linux Python 3.10, 3.11, 3.12 and 3.14. Each job reported **370 passed**; package compile step passed.

The M48 graph remains project-local and reference-only. M49 retrieval remains lexical/deterministic and bounded. M50 preserves all existing Library controls and specialist workspaces while reducing their default visual footprint. Consolidated human workflow, listening, target-device and visual acceptance remains deferred until the implementation milestones are complete.


## M48-A2 — project archive and review references — 27 December 2026

Added explicit, atomic indexing from the existing M47 project material archive and M36 review log into the M48 Creative Work Graph.

- Material assets are revision-addressed using the asset ID and content hash; related-material references are retained.
- Material annotations become context references; their canonical values remain in the archive.
- Material relationships become directed edges with the source relationship ID and evidence retained.
- M36 proposals become candidate references; M36 approvals/rejections become decision references linked to their proposal and project.
- The operation is idempotent and atomic: invalid archive/review schemas or malformed references do not leave partial graph state.
- No audio, Score events or complete proposal payloads are copied into the graph.

**Verification:** workflow [#52110926332](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/52110926332) passed on Windows and Linux Python 3.10, 3.11, 3.12 and 3.14. Each job reported **372 passed**; package compile and configured smoke checks passed.
