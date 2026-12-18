# Reawarp — Intelligent Creative Laboratory

**Strategic vision and product thesis**
**Strategy baseline:** 7 December 2026
**Status:** Proposed direction for staged validation. This document does not claim that proposed capabilities are implemented.

## 1. Executive thesis

Reawarp should evolve from a deterministic IDM composition and sound-design laboratory into an **inspectable creative systems laboratory**: a place where a creator can define an artistic question, assemble materials, describe what must remain recognisable, explore controlled transformations, compare outcomes, preserve decisions and eventually translate a shared creative idea across media.

The differentiator is not an AI that makes finished art on command. It is a system that helps a creator **think, experiment, perceive relationships and develop material over time**.

Its central operating loop is:

1. **Intent** — define the artistic question, context, anchors, constraints and desired kind of change.
2. **Material** — select source assets, motifs, sound objects, images, gestures, references and their provenance.
3. **Model** — represent identity, relationships, temporal structure, roles, attention and transformation permissions.
4. **Propose** — generate a small set of inspectable experiments, not an unbounded stream of outputs.
5. **Render** — execute accepted plans through deterministic, domain-specific engines.
6. **Perceive** — inspect technical evidence and audition or view the result in context.
7. **Decide** — keep, reject, revise, freeze, branch or restore.
8. **Remember** — preserve the inputs, changes, comparisons, notes and reasons so the work can continue later.

The first-class product remains a serious IDM instrument. Expansion beyond music must emerge from shared creative concepts that already matter to IDM: identity, transformation, nested time, repetition, expectation, contrast, attention, space, material and memory.

## 2. What Reawarp should become — and what it should not

### Product identity

**Reawarp is a creative laboratory for structured transformation.** Audio is its first and most mature domain. The long-term platform may support audiovisual composition, motion, installation, interactive environments, procedural design and research workflows, but those are adapters over a stable creative core—not reasons to rewrite the audio engine.

Reawarp should feel closer to a hybrid of:

- a composer’s instrument and sound-object laboratory;
- a research workbench where hypotheses, variants and observations are traceable;
- a generative system with memory and bounded agency;
- a modular creative environment in which one material can be understood and transformed in several ways.

### Non-goals

- Do not become a general-purpose DAW by accumulating conventional DAW features.
- Do not replace the deterministic Score/render pipeline with opaque end-to-end audio generation.
- Do not make an LLM the authority on musical quality or artistic intent.
- Do not expose every internal parameter in the main UI.
- Do not turn every feature into an AI feature.
- Do not implement audio, video, 3D, lighting, game, installation and research adapters simultaneously.
- Do not rank artistic quality using one scalar metric.
- Do not introduce mandatory cloud services, mandatory GPUs or large model downloads into the default installation.
- Do not infer permission to use, train on or redistribute source materials from the fact that they are present in a local library.

## 3. Foundations from the four IDM guides

The four guides in docs/guides remain the governing creative references:

- IDM Field Guide — shared vocabulary and foundational practice.
- IDM Composition Atlas — patterns, phrases, forms, relationships and arrangement.
- IDM Sound Design, Synthesis and Hybrid Sound Architecture — sound as constructed material and behaviour.
- IDM Advanced Composition and Generative Systems — perception, musical identity, hierarchical generation and evaluation.

The new strategy should preserve these principles as engineering constraints:

1. **Identity before accumulation.** Build from a small number of memorable materials instead of stacking unrelated layers.
2. **A reference is a compositional resource.** A stable pulse, repeated gesture, timbral anchor, spatial reference or deliberate absence can make extreme change legible.
3. **Development is hierarchical.** Sample, event, gesture, pattern, phrase, section and whole-work decisions need distinct scopes and memory.
4. **Mutation is permissioned.** Every transformation should declare what may change, what must remain, how far it may move, when it may happen and when it must stop.
5. **A phrase is perceptual, not a bar-count preset.** It can be asymmetric, interrupted, open, fragmentary or defined by a gesture.
6. **A sound object has identity.** Source, excitation, resonance, transient, body, tail, spectrum, envelope, motion, space and role are inspectable dimensions.
7. **Orchestration is attention design.** Foreground, midground, background, masking, density, register and silence are compositional decisions.
8. **Complexity is not entropy.** Event density, statistical unpredictability and listener-perceived complexity are different.
9. **A surprise needs context.** The listener must have an opportunity to learn a reference before its mutation can have meaning.
10. **Listening remains authoritative for artistic judgment.** Objective descriptors diagnose and explain; they do not decide whether music is good.
11. **Generation is not finishing.** Candidate selection, manual editing, subtraction, arrangement, print, mix checks and archiving are part of the instrument.

## 4. The shared creative substrate

The long-term architecture should introduce a **Creative Work Graph** only when a concrete cross-domain workflow needs it. It must not replace the Score or become a generic graph framework for its own sake.

A Creative Work Graph connects typed objects and relationships:

| Object              | Meaning                                                                                             |
| ------------------- | --------------------------------------------------------------------------------------------------- |
| Work / Project      | A durable creative context with versions, intent and output targets                                 |
| Intent / Constraint | Artistic question, desired effect, invariants, boundaries and permissions                           |
| Material            | A source asset, recording, image, video, sound object, motif, gesture or reference                  |
| Identity            | The dimensions that make an object recognisable across transformations                              |
| Role                | A function in a composition or scene: anchor, foreground, counterline, background, transition, etc. |
| Span                | A temporal or spatial extent; audio Score spans retain rational musical time                        |
| Event / Gesture     | A typed occurrence, action or control event                                                         |
| Transformation      | A declared, parameterised and versioned operation over one or more inputs                           |
| Candidate           | A proposed alternative with its parent, plan, seed and differences                                  |
| Observation         | A measured feature, diagnostic, listening note or visual inspection                                 |
| Decision            | A human-authored keep, reject, revise, freeze, branch or restore action                             |
| Provenance          | Source hashes, software/model versions, parameter deltas and lineage                                |

Relationships should be explicit: derived-from, contains, plays-role, precedes, overlaps, transforms, references, supports-intent, contradicts, selected-as and observed-in.

### Important boundary

The shared graph stores creative relationships and cross-domain references. It does not force every domain into a universal event clock.

- Audio composition keeps the canonical Score, rational beat positions, tempo/meter maps, events, renderers and aligned stems.
- Video keeps frame/timecode semantics, source clips and edit decisions.
- Motion keeps trajectories, keyframes, rigs and spatial transforms.
- Lighting/performance keeps cue timing, device capabilities and safety bounds.
- Interactive systems keep state machines, event triggers and runtime policies.

Adapters translate between domains through explicit contracts. Lossy conversions must be declared rather than silently flattening richer data.

## 5. Intelligence architecture — capability modules

These modules are responsibilities, not a mandate to create one Python package per heading. Start with small interfaces and integrate them only where the repository has a clear seam.

### 5.1 Intent Compiler

Converts natural-language or form-based creative direction into a versioned, inspectable brief.

It should identify:

- central question or tension;
- output medium and use context;
- identity-bearing anchors and optional A/B/C materials;
- reference/pulse policy;
- desired contrasts and development arc;
- source/material constraints;
- mutation permissions and invariants;
- technical delivery requirements;
- uncertainty and questions requiring human confirmation.

A language model may help draft the brief, but the user sees and edits the structured result before it affects generation. It must not invent source IDs or overwrite declared constraints.

### 5.2 Material Intelligence

Builds a useful map of the creator’s actual materials.

For audio: waveform and onset features, spectral descriptors, envelope, pitch/noise character, rhythmic activity, channel/spatial information, source identity, tags and optional audio embeddings.

For other media: duration, dimensions, frame/keypoint summaries, object/scene descriptors, motion trajectories, metadata and optional visual embeddings.

Use a layered evidence model:

- deterministic hand-crafted descriptors as the baseline;
- optional learned embeddings for semantic and cross-modal retrieval;
- human tags and annotations as first-class evidence;
- model output with model identity, version, confidence and feature configuration.

Embeddings are search aids, not facts about artistic identity. Retain raw descriptors and original assets.

### 5.3 Identity and Motif Model

Tracks what should remain recognisable through change. For audio, a motif can have separate pitch, interval, rhythm, duration, articulation, timbre, register, sample, envelope, spatial and silence dimensions.

A transformation should produce an identity report:

- changed dimensions;
- preserved dimensions;
- uncertain or unmeasured dimensions;
- source and candidate lineage.

Identity is often multidimensional. A rhythmic motif can remain recognisable after its pitch changes; a sound object can keep its envelope while its spectrum changes.

### 5.4 Hierarchical Creative Director

Plans development across nested scales. It should reason about phrase functions, motif returns, transitions, attention hand-offs, density and energy trajectories, stable anchors, delayed events, interruption, suspension and closure.

The Director should be bounded and inspectable:

- it proposes a plan and decision boundary;
- deterministic rules enforce hard constraints;
- random streams are independent by stable object and scale identity;
- state has explicit memory and hysteresis;
- no unrelated region changes when one local layer is regenerated;
- the composer can freeze or override any decision.

### 5.5 Perceptual and Attention Model

Analyses how the current material may be grouped and heard: foreground/background, onset synchrony, spectral/temporal overlap, register competition, masking, density and spatial separation.

Initially use explainable signal-analysis methods. Any learned perception model is an optional advisor. Its results must include evidence windows, method, confidence and known limitations.

It may say “these roles overlap in this frequency/time region”; it must not say “this mix is artistically bad.”

### 5.6 Transformation Planner

Selects and parameterises allowed operations: slicing, resampling, fragmentation, inversion, displacement, re-orchestration, spectral translation, granular treatment, register shifts, spatial transformations and domain-specific equivalents.

Every proposal declares:

- target object and revision;
- operation and version;
- mutable and invariant fields;
- parameter bounds;
- deterministic seed policy;
- expected effect and uncertainty;
- required render/preview method;
- rollback path.

### 5.7 Candidate and Experiment Engine

Creates small, diverse, reproducible candidate sets from a frozen base. It should support controlled experiments and contrastive exploration, not optimise one generic score.

Useful methods include:

- rule and constraint search;
- hierarchical sampling;
- bounded parameter sweeps;
- evolutionary search where a human selects the fitness signals;
- Bayesian/active search to reduce repetitive audition;
- novelty/diversity filters that avoid duplicate candidates.

Candidates need matched-context audition and clear deltas. The system should explain what each variant tests.

### 5.8 Critical Review and Creative Memory

Joins technical evidence with human observations. Capture A/B context, loudness matching, mono/low-level checks, role subtraction, invariance tests, notes, decision, and reasons. Preserve negative results and rejected branches, not only favourites.

Memory should be local and provenance-first:

- exact project/candidate revisions;
- source and render hashes;
- generator/processor/model versions;
- intent and mutation contracts;
- observations and human choices;
- optional searchable summaries/embeddings derived from the same local records.

The system may retrieve a past experiment but must not silently reinterpret old notes as permanent preference rules.

### 5.9 Sound-Object Workshop

Connect the existing M21/M31 sound-object work to phrase and arrangement identity. A sound can be designed as layers and behaviour, then printed as a new immutable asset with complete transformation lineage. Later, the same object description can feed visual or spatial adapters.

### 5.10 Cross-Modal Adapter Layer

Only after the audio intelligence loop proves useful, create a narrow audio-to-visual adapter. It should map meaningful phrase/role/gesture concepts—not simply raw FFT bins—to image, motion, lighting or scene behaviours.

A sound object might map:

- transient sharpness to a brief geometric impulse;
- resonant modes to persistent forms or oscillation;
- decay to visual persistence;
- spatial motion to trajectory;
- motif recurrence to a recognisable visual return.

The mapping must be artist-editable and deterministic when required.

## 6. Beyond music: coherent use cases

Cross-domain expansion should be justified by complete workflows with an output and a human review loop.

### Workflow A — Sound-object to visual organism

1. Select a Reawarp sound object with transient/body/tail layers and an identity description.
2. Inspect its envelope, resonant modes, spectrum and spatial behaviour.
3. Choose an existing visual grammar or create a simple parameterised one.
4. Map the sound-object properties to visual motion, persistence, scale, texture and spatial distribution.
5. Render a short visual study synchronised to the source sound.
6. Compare variants and freeze the chosen mapping as a reusable instrument.

The result is not an arbitrary audio visualiser: it is a visual counterpart to a deliberately designed sound object.

### Workflow B — IDM phrase grammar drives a music video

1. Freeze the canonical Score and identify phrase functions, anchor motifs, returns, interruptions and transitions.
2. Create shot/clip/material groups and visual motifs associated with musical roles.
3. Map phrases to montage spans and transitions to explicit visual transformations.
4. Let musical attention drive figure/ground, pacing and visual density.
5. Render a deterministic offline edit plan, then allow manual timing and footage replacement.
6. Reopen the work and trace each cut or visual change to its score cue and source material.

The Score remains authoritative for music; the video timeline remains authoritative for picture. The link is a synchronised scene graph, not a flattened timeline.

### Workflow C — Material archive as a discovery environment

1. Import recordings and other assets without copying or renaming them silently.
2. Extract deterministic descriptors and optionally compute local embeddings.
3. Search by sound qualities, source, role, rhythm, spatial character or natural-language concepts.
4. Explore neighbourhoods and contrast pairs; audition in context.
5. Create new sound objects or motifs from selected sources.
6. Record the question, transformations, failed experiments and discoveries.

This makes the library a laboratory for discovering relationships between materials, not just a file browser.

### Workflow D — Interactive installation or game environment

1. Author a world/scene brief and a vocabulary of sound objects, visual forms, spaces and interactive states.
2. Define event triggers such as user presence, movement, time, scene entry or system state.
3. Build bounded state transitions with stable motifs and controlled variation.
4. Use Reawarp's deterministic event and sound-object tools to create authored material; use a separate runtime adapter for interactive playback.
5. Verify transition coverage, safe limits, resource budgets and graceful failure.
6. Preserve both the authored content and the runtime rules as a reproducible installation package.

Do not make the offline compositor a live game runtime. Offline creation and interactive execution have different reliability and timing requirements.

## 7. UI and interaction direction

Keep the current PySide6/pyqtgraph application. Evolve it through workbenches and service boundaries rather than a wholesale UI rewrite.

A plausible workspace model:

- **Intent** — brief, materials, anchors, invariants and output target.
- **Materials** — searchable asset library, sound-object inspection, tags and similarity/semantic results.
- **Compose** — Generator, phrase/motif grammar, temporal director and Score.
- **Transform** — sound-object workshop, mutation proposals and bounded experiment controls.
- **Compare** — candidate gallery, matched A/B, contextual audition, ablation and review notes.
- **Arrange** — Score-native arrangement, transitions, print and delivery.
- **Scenes** — later audiovisual/interactive graph and export adapters.
- **History** — project genealogy, experiment log, provenance and restore.

Expose high-level intent first. Advanced numeric parameters stay available through focused inspectors. A command/search bar may translate natural language into proposed actions, but every action should preview a concrete diff before application.

A good candidate card explains: “same motif and phrase length; new articulation and register; anchor preserved; this test explores distance and tension.”

## 8. Technology posture

Use current repository architecture as the boundary:

- Python/NumPy remains the deterministic core.
- Canonical Score and renderers remain the audio execution contract.
- SQLite and project manifests remain the durable asset/provenance foundation.
- PySide6/pyqtgraph remains the desktop UI.
- Optional adapters should load lazily and fail with a clear unavailable state.
- ML inference must be behind typed interfaces and must not import heavy frameworks from core modules.

Research candidates, not automatic dependencies:

- CLAP-like language/audio contrastive embeddings for semantic retrieval.
- ONNX Runtime as one possible optional inference backend where a suitable exported model and target performance exist.
- PyTorch/torchaudio for experimentation and model development, not necessarily for the default application.
- Learned audio encoders and music-structure models for retrieval or analysis, not automatic composition authority.
- Video/image encoders for later cross-modal indexing, subject to model license, weight availability and privacy review.
- Text models for intent-brief drafting, explanations and retrieval—not raw event ownership.

Before adopting any model, record its model-card URL, exact revision/hash, weights size, runtime/license, training-data note, platform support, CPU/GPU requirements, inference latency, offline behaviour and redistribution constraints. A package's software license does not automatically clear its model weights or training data.

## 9. Research and reference landscape

These are starting points observed in the 2024–2026 research/product scan. They illustrate techniques or workflows; none should be copied as a product specification without a separate verification pass.

| Reference                                                                                                                                                        | Why it matters to Reawarp                                                                                                                   | Caution                                                                                                                                               |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| ProGress — Structured Music Generation via Graph Diffusion and Hierarchical Music Analysis (2025 preprint) — https://arxiv.org/abs/2510.10249                    | Phrase libraries, structure-aware analysis and phrase fusion demonstrate the value of hierarchy over undifferentiated long-form generation. | Research baseline, not a drop-in architecture or proof of IDM-quality generation.                                                                     |
| “Studies for”: Human-AI Co-Creative Sound Artwork Using a Real-time Multi-channel Sound Generation Model (2025/2026 preprint) — https://arxiv.org/abs/2510.25228 | Artist feedback, artist-specific material archives and unexpected but identity-aware outputs are valuable co-creative patterns.             | Exhibition-scale bespoke model; do not assume its training/runtime setup is lightweight or generally reusable.                                        |
| FlashFoley — Sony AI, 2026 research announcement — https://ai.sony/archive/advancing-ai-highlights-from-march-2026                                               | Sketch-conditioned, interactive sound generation is a useful example of fast feedback and fine-grained control.                             | Validate actual repository, model weights, hardware needs and license before any adoption.                                                            |
| Stable Audio Open 1.0 — model card and paper — https://huggingface.co/stabilityai/stable-audio-open-1.0 and https://arxiv.org/abs/2407.14358                     | Open-weight audio generation is useful as an optional source-material generator or comparison baseline.                                     | Model-card license and commercial conditions are distinct from Reawarp's MIT license; output control is not a replacement for Score-first generation. |
| CLAP — https://arxiv.org/abs/2206.04769                                                                                                                          | A language/audio embedding space suggests semantic search across local material collections.                                                | Embedding similarity is not a reliable artistic similarity or quality measure.                                                                        |
| ELI's Lab Framework (ELF) — https://github.com/ProjectEli/ELF                                                                                                    | Research provenance patterns: record hypothesis, changed inputs, result, observation and lesson.                                            | Reuse the traceability principle; avoid coupling Reawarp to unrelated research framework internals.                                                   |

Research dates, model availability, license terms and repository state must be rechecked when a dependency decision is made. Keep a machine-readable research register with a checked date and evidence link.

## 10. Differentiated feature concepts

1. **Identity-aware transformation** — choose what a motif or sound object should retain, then inspect the exact identity dimensions that changed.
2. **The Creative Director** — a bounded planner that proposes phrase/section developments with memory, hysteresis and explicit stop conditions.
3. **Counterfactual audition** — ask what changes if one layer disappears, shifts register, loses its transient, or returns later; compare the same context at matched level.
4. **Material constellations** — navigate source assets by measurable and learned relationships, then discover surprising pairings without losing provenance.
5. **Creative experiments as first-class objects** — every candidate has a hypothesis, controlled delta, result, observation and decision.
6. **Perceptual attention map** — understand how foreground and background trade places, where masking is useful and when negative space becomes structural.
7. **Motif-to-media translation** — give the same identity-bearing motif a sound, visual and motion expression without flattening it to a generic visualiser.
8. **A living archive of rejected paths** — retrieve past experiments and why they were abandoned, so future exploration is cumulative rather than repetitive.
9. **Interactive scene grammar** — translate authored motifs, states and temporal rules into a deterministic yet bounded installation/game runtime.
10. **One creative brief, multiple outputs** — use the same intent and shared graph to coordinate audio, video, motion and spatial cues while keeping each domain's native timeline intact.

## 11. Strategic rule

**Build the intelligence loop before building the multimodal platform.**

The first proof is not a flashy AI music video. It is a composer entering a clear brief, selecting a real source, receiving a few well-explained candidates that preserve declared invariants, hearing them in context, selecting one and reopening the exact decision later.

Once that loop is trusted in audio, the same intent/material/transformation/provenance architecture can support one carefully chosen audiovisual vertical slice.

### Reassessment decision — 7 December 2026

The first cross-modal proof should be an **offline visual-form study driven by a frozen Score and Arrangement**: selected phrase and section boundaries, motif returns, attention hand-offs and the ending map to a small deterministic visual scene plan. Musical beat references stay exact and native to Score; the visual plan owns frame-rate/timecode and visual state. Do not begin with real-time FFT wallpaper, a general video editor, video diffusion or an installation runtime.

The shared Creative Work Graph is a lightweight index of Work, Material, Transformation, Candidate, Context/Experiment, Decision and Artifact references. It must not copy or replace complete Score events, sound-object patches, audio buffers or any future visual/motion-native data model. See [the 7 December strategic reassessment](../STRATEGIC_REASSESSMENT_2026_12_07.md).

 
## Philosophy alignment — THE UNFIXED (18 December 2026)

THE UNFIXED is a governing design reference for how Reawarp models creative identity, representation, interpretation and agency. This is a cross-domain design influence, not a transfer of gender categories into music.

### Principles translated into Reawarp

1. **Identity is not its presentation.** A motif, sound object, phrase or work must not be identified solely by one timbre, register, waveform, instrument, pattern or style label. Keep identity-bearing relationships separate from their current realisation.
2. **Neutrality is not a default midpoint.** Do not create a single “balanced” profile or imply that an average of two poles is inherently neutral or superior. Stable, ambiguous, asymmetric, specific, fluid, repetitive, disruptive and context-sensitive outcomes are all legitimate artistic choices.
3. **Self-definition and authorship have priority.** Creator-authored intent, named anchors, constraints and desired outcomes outrank system inference. Where intent is absent, represent it as unknown rather than filling it with a guessed artistic preference.
4. **Perception is contextual evidence, not identity truth.** Listener descriptions, descriptor vectors, classifier outputs and retrieval similarities are observations tied to a task, context, population and method. They must not silently become a canonical identity label or an artistic quality score.
5. **Preserve plurality and disagreement.** Multiple interpretations or valid candidate directions may coexist. A system may show trade-offs and evidence, but must not flatten them into a single scalar “best” answer.
6. **Transformation does not require erasure.** Make changed, preserved, weakened, absent and uncertain identity dimensions visible. A transformation may intentionally break identity; that is an explicit creative permission, not automatically a failure.
7. **Specificity over category templates.** Prefer a concrete work-specific brief and material history over genre/persona archetypes or inferred creator profiles.
8. **Context and provenance are part of meaning.** Source, role, function, temporal placement, cultural reference, transformation history and listening conditions should remain traceable when material changes form.
9. **Privacy is not a puzzle.** Do not infer personal identity, profile the creator from rejected work or expose unnecessary metadata. Optional memory must remain project-scoped, inspectable, exportable and deletable.
10. **Accessibility and plurality are operational.** Keep naming, annotations, user-authored role labels, multilingual text, consent and unknown/declined states available rather than forcing a rigid taxonomy.

### Explicit non-goals

- No “nonbinary music” preset, gender-coded timbre taxonomy or assumed androgynous sound.
- No universal identity vector that claims to define the essence of every material.
- No model inference of a creator's personal identity, taste or psychology from their work.
- No treatment of listener consensus as proof of authorial intent.
- No mandatory ambiguity: a deliberate, stable and clearly defined musical identity is as valid as a fluid or ambiguous one.
- No automatic deletion or suppression of rejected candidates; keep them as project history unless the creator chooses otherwise.

### Practical review questions

For every new intelligence or evaluation feature ask: Whose definition of identity is represented? Which layer is measured, interpreted or authored? What context is missing? Which alternatives or disagreements are being hidden? Can the creator decline a label? Can they state that an invariant may intentionally be broken? Is the result reversible and attributable to the exact source revision?


## Philosophy alignment

See [THE UNFIXED × Reawarp — Philosophy Alignment](UNFIXED_ALIGNMENT.md) for the detailed cross-project interpretation and review checklist. THE UNFIXED informs authorship, epistemic humility, context and plural creative possibilities; it does not impose a gendered music aesthetic or a universal ambiguity requirement.
