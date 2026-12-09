# Reawarp — Strategic Reassessment and Decision Record

**Review date:** 7 December 2026  
**Repository:** [ilyaminineli/eli_lab-reawarp](https://github.com/ilyaminineli/eli_lab-reawarp)  
**Audited baseline:** `main` at `9f0801ed8bca74bcd57b21846ffe76aa4c3b5801` (1 December 2026)  
**Strategy branch at review start:** `strategy/intelligent-creative-lab` at `8d7ee8e10459e82c825230a14cbf783d644802aa`  
**Related review:** [Draft PR #33](https://github.com/ilyaminineli/eli_lab-reawarp/pull/33)  
**Status:** Source-level reassessment recorded; no application code or runtime tests executed in this review.

This document records verified repository facts, interpretations and accepted strategic decisions. It is not a claim that M35 has been implemented or that the application has passed acceptance.

---

## 1. Executive decisions

1. **Preserve Reawarp's identity:** a deterministic, identity-aware IDM composition, sound-design and arrangement instrument. The product is not a generic AI music generator, autonomous producer, DAW replacement or model showcase.
2. **Keep the canonical Score and audio pipeline authoritative.** Keep rational-beat musical time and existing native audio structures. A future Creative Work Graph references native objects; it does not replace or normalize them into a universal timeline.
3. **Do not start M36–M42 implementation until M35 is closed.** The latest main and strategy CI runs fail before collecting any tests because the tracked repository has no `tests/` paths while pytest is configured with `testpaths = ["tests"]`.
4. **Correct the M27 status description.** The Generator intent editor is connected to the actual MainWindow generation, project metadata and load/restore paths. The remaining M27 boundary is the distinction between generation-level `GenerationConfig` mutation and scheduled event/pattern/phrase/section-local mutation. The latter is not delivered by the current adapter.
5. **Keep deterministic material analysis first.** Reuse `library/features.py` and `library/store.py`; do not install a learned embedding model until it beats the existing transparent retrieval baseline on a curated Reawarp evaluation set.
6. **Make M36 a minimal phrase-level proposal-to-audition-to-decision slice.** Reuse M28 candidates and M32 context/audition services. Build only the validation, revision and approval transaction needed to make that workflow safe.
7. **Make M40 an offline Score-to-visual-form study.** Map frozen phrase/section/attention relationships to a small visual scene plan. Do not begin with live FFT-reactive visuals, video diffusion, a general NLE or a replacement for ELI LAB AVTranslator.
8. **Treat rejected work as valuable history, not as a permanent user profile.** Store explicit experiment context and human decisions, with opt-out, archive/export and deletion/retention controls.

## 2. Repository snapshot and scope

### 2.1 Verified repository facts

| Item                        | Observed                                                               |
| --------------------------- | ---------------------------------------------------------------------- |
| Default branch              | `main`                                                                 |
| Audited main HEAD           | `9f0801ed8bca74bcd57b21846ffe76aa4c3b5801`                             |
| Main HEAD date/message      | 1 December 2026 · `reformatting the code`                              |
| Project version             | `0.12.0`                                                               |
| Python support              | `>=3.10`                                                               |
| Required runtime dependency | `numpy>=1.24`                                                          |
| Package license             | MIT                                                                    |
| Desktop stack               | Optional PySide6 / pyqtgraph                                           |
| Recursive tree size         | 307 entries at audited main HEAD                                       |
| Test paths                  | No tracked path beginning with `tests/` or `test/` in the audited tree |
| Strategy change             | Draft PR #33 from `strategy/intelligent-creative-lab` to `main`        |

Relevant source and configuration: `pyproject.toml`, `requirements.txt`, `.github/workflows/smoke.yml`, `src/reawarp/`, `docs/MILESTONES.md`, `docs/ROADMAP.md`.

### 2.2 Actual architecture observed

The source tree already has substantial domain separation:

- **Intent and composition:** `src/reawarp/composition/brief.py`, `director.py`, `motifs.py`, `phrases.py`, `transitions.py`, `section_memory.py`, `endings.py`, `arrangement.py`.
- **Canonical musical model:** `src/reawarp/score/model.py`, `events.py`, `time.py`, `motif.py`, `attention.py`, `render.py`.
- **Synthesis and sound identity:** `src/reawarp/synthesis/sound_object.py`, `workshop.py`, `score_samples.py`, `score_voices.py`.
- **Material library:** `src/reawarp/library/features.py`, `store.py`, `catalog.py`.
- **Desktop workspaces:** `src/reawarp/ui/pages/composition_intent.py`, `phrase_workbench.py`, `attention_map.py`, `sound_object_editor.py`, `arrangement_editor.py`, `library.py`.
- **Persistence and production:** existing project/archive, MIDI, variation, listening, routing and export services.

The declared dependency posture is appropriate for the strategy: NumPy is the required baseline; audio I/O, SciPy, librosa, MIDI, Pyo, soundfont and desktop libraries are optional extras. Keep new ML runtimes out of the core import path.

### 2.3 CI failure: diagnosed from workflow logs

The two newest relevant workflow runs inspected were:

- [Main run #556](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/46758875303), commit `9f0801e`, 1 December 2026.
- [Strategy PR run #557](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/47736880539), commit `8d7ee8e`, 7 December 2026.

Both runs failed in all configured jobs: Windows regression and Linux Python 3.10, 3.11 and 3.12.

Observed sequence:

1. Dependency installation succeeded.
2. `python -m compileall -q src/reawarp` succeeded.
3. `python -m pytest -q` reached pytest but did not collect a test.
4. Pytest reported: `No files were found in testpaths; consider removing or adjusting your testpaths configuration. Searching recursively from the current directory instead.`
5. The Linux pytest process exited with code 5 (no tests collected). The Windows job also stopped at this step with the same no-test-files warning.
6. All later CI smoke/benchmark steps were skipped.

The workflow in `.github/workflows/smoke.yml` explicitly invokes pytest. `pyproject.toml` configures `testpaths = ["tests"]`. The audited Git tree has no tracked `tests/` directory. This is a **test-suite/repository-integrity blocker**, not evidence of a conventional assertion failure in Reawarp functionality.

Important documentation correction: `docs/IMPLEMENTATION_NOTES.md` contains both an inventory note that no unit-test suite is checked in and a Validation paragraph claiming a maintained pytest suite covers multiple systems. The latter is not supported by the audited tree or current Actions logs. Until real tests are committed and run, do not describe current CI as regression coverage. The CI workflow's smoke steps do not execute after pytest fails.

M35 must determine whether tests were accidentally omitted, are held elsewhere, or need to be reconstructed from prior implementation contracts. Do not merely remove `testpaths` or change CI to accept zero tests. The acceptance condition is that meaningful tests are tracked, discovered and executed.

## 3. M27–M34 implementation/status reconciliation

Status labels below distinguish source presence from test and artistic acceptance. The absence of tracked tests means automated coverage is not verified in the current audited tree.

| Milestone                                          | Source-level reality observed                                                                                                                                                                                                                                                                                                                                                                                                                               | Current status / remaining acceptance                                                                                                                                                                                              |
| -------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| M27 — Artistic intent and mutation contracts       | Versioned `CompositionBrief`, material and source references, `MutationContract`, source-family resolver and bounded `GenerationConfig` exploration exist in `composition/brief.py`. `CompositionIntentEditor` is mounted in `MainWindow`; `MainWindow` compiles the brief for `ReawarpEngine.generate(..., composition_brief=..., bounded_exploration=...)`, can attach resolved intent to project metadata, and restores saved intent after project load. | **Implemented for the Generator / GenerationConfig path.** Event/pattern/phrase/section-local scheduled mutation inside an arrangement remains follow-on work. No current automated coverage can be claimed from the audited tree. |
| M28 — Phrase grammar and frozen candidates         | Rational-beat phrase spans, motif identity/family, transformation records, candidate batches, freeze/branch/restore and phrase context routines exist in `composition/phrases.py`; UI exists in `ui/pages/phrase_workbench.py`.                                                                                                                                                                                                                             | **Partial / human acceptance open.** Contextual audition and matched A/B exist in source; edge cases and musical acceptance remain. Sound-object-aware phrase transformation is an identified integration follow-on.               |
| M29 — Perceptual orchestration and attention       | Score-native attention roles/spans, descriptor estimates, competition/handoff diagnostics, review records and UI exist in `score/attention.py`, `score/orchestration_intent.py`, `ui/pages/attention_map.py`. M29 history records render-facing Focus/Recede and gesture-aware MIDI behaviour.                                                                                                                                                              | **Partial / human acceptance open.** Keep the distinction between symbolic descriptor proxies and actual psychoacoustic analysis. Target-system listening and complete figure/ground acceptance remain.                            |
| M30 — Transition, section memory and endings       | `composition/transitions.py`, `section_memory.py` and `endings.py` contain versioned transition plans, bounded immutable section snapshots, expectations, return opportunities and ending plans/director.                                                                                                                                                                                                                                                   | **Core models present / human acceptance open.** Do not imply that silent Score markers alone prove audible transition/ending quality. Validate consumers and listening behaviour.                                                 |
| M31 — Sound-object workshop and lineage            | `synthesis/sound_object.py` contains versioned source/processing identity, layers, transformation records, hashes and NumPy-based hybrid rendering; Sound Object Editor UI exists.                                                                                                                                                                                                                                                                          | **Core implementation present / human acceptance open.** Verify print lineage and the remaining phrase/stem/FX-context integrations against actual consumers.                                                                      |
| M32 — Critical listening and contextual evaluation | Current milestone records describe disposable context auditions, role subtraction, invariance probes, undo/redo review, diagnostics and human prompts.                                                                                                                                                                                                                                                                                                      | **Core services described / human acceptance open.** Verify current consumers and end-to-end full-FX comparison; no current pytest evidence.                                                                                       |
| M33 — Arrangement and print-to-track               | `composition/arrangement.py` and `ui/pages/arrangement_editor.py` contain Score-native phrase assembly, edit history, cue editing, freeze/branch and a human finishing checklist.                                                                                                                                                                                                                                                                           | **Core implementation present / human acceptance open.** Verify export/reopen, dry print suitability and target-Windows acceptance.                                                                                                |
| M34 — Audio-conditioned composition / further DSP  | Existing roadmap marks this as a research gate.                                                                                                                                                                                                                                                                                                                                                                                                             | **Research-gated.** No queued implementation until a real compositional problem, static baseline, objective test and listening benefit are demonstrated.                                                                           |

### 3.1 Confirmed M27 call path

The earlier 26 November re-audit caveat that M27's Generator consumer was not found is superseded by this source inspection:

- `src/reawarp/ui/pages/composition_intent.py`: editor authors the versioned brief and mutation permissions.
- `src/reawarp/ui/main_window.py`: imports and mounts `CompositionIntentEditor`; connects `applyRequested`; prepares the brief before generation and passes it to `ReawarpEngine.generate`.
- `MainWindow._intent_apply_to_project`: resolves and writes `m27_composition_brief` and resolved intent into project metadata without rerendering.
- `MainWindow._restore_m27_generator_context`: restores the brief and exploration state from project metadata.
- `src/reawarp/composition/brief.py`: owns schemas, source resolution, mutation contracts and bounded field exploration.

The remaining scope is precise: declared mutation scopes include event, pattern, phrase and section, but the first executable adapter mutates allowed GenerationConfig fields at generation time. It is not a general scheduler of local mutation events at each scope.

## 4. Strategic product and architecture decisions

### 4.1 Product identity

Reawarp is a **deterministic, identity-aware IDM composition and sound-design instrument with inspectable creative development**. Its distinct value is the continuity between material, motif identity, transformations, phrase/section development, attention, listening decisions and finished arrangement.

Do not optimize for maximum autonomous generation. Optimize for useful musical agency: the composer can formulate, inspect, compare, reject, freeze, arrange and finish without losing source identity or the compositional thread.

### 4.2 Smallest useful Creative Work Graph

Use a small reference/lineage graph, not a universal media object model or database-first redesign.

Proposed node concepts:

- `Work`: a composition/project identity.
- `Material`: source asset, motif, phrase, sound object or future domain object.
- `Transformation`: an operation with source revision, parameters, preserved/changed dimensions and seed/provenance.
- `Candidate`: an immutable alternative with parent lineage and artifact hashes.
- `Context`: a comparison/listening/viewing context, including exact native-domain time references.
- `Decision`: explicit accept/reject/defer/revise/freeze/branch action and rationale.
- `Artifact`: rendered audio, print, export or future visual output.

Minimal edge concepts: `derived_from`, `uses_material`, `compared_in`, `accepted_as`, `exported_as`.

This graph should index references, revisions, hashes and decisions. It should not duplicate full event streams, synth patches, audio buffers or future scene data. Keep the native Score authoritative for musical events, rational beats, tempo/meter maps and rendering. A future visual plan owns frame/timecode and scene-native semantics. A motion runtime owns keyframes/interpolation. Cross-domain adapters carry explicit mappings; they must not flatten native time into floating-point seconds.

### 4.3 Identity, memory and proposals

- Keep motif and sound-object identity contracts domain-specific initially, but use a common lineage vocabulary: stable ID, revision, source hash, operation/version, parameters, seed lineage, preserved dimensions, changed dimensions and output hash.
- Treat identity as a combination of measurable descriptors, authored tags and explicit invariants. Machine-verifiable properties must be distinguished from human judgments of recognizability.
- Use a rule-based hierarchical director first. Event, phrase, section and whole-work decisions need separate permissions, memory, seed streams, decision boundaries, hysteresis and stop conditions. No-change repetition is a valid proposal.
- Use objective descriptors to inform listening, never to rank artistic quality.
- Preserve rejected candidates and reasons as experiment records, not as an opaque permanent user preference profile. Human notes must remain distinct from model-generated summaries. Retention, deletion and opt-out must be explicit.

### 4.4 Safe proposal boundary

Inference returns annotations or proposals, never direct project mutations. Candidate rendering uses detached copies and new artifacts. Application requires:

1. exact source/project revision and hashes;
2. schema, permission, invariant and bounds validation;
3. readable before/after diff and contextual preview;
4. explicit user approval;
5. revision recheck at apply time;
6. validated postconditions;
7. provenance and rollback record.

No generated code execution. No private-project/audio upload without a separate explicit user action. Core NumPy workflows must work without ML extras; optional providers are lazy-loaded.

## 5. Three priority creative workflows

### Workflow A — Motif family development

1. Select a phrase in Phrase Workbench.
2. Confirm its identity: essential rhythm/accent, mutable pitch/timbre/register or other dimensions.
3. Request a small bounded transformation set such as displacement, fragmentation or re-orchestration.
4. Inspect preserved/changed dimensions and candidate lineage.
5. Audition source and candidates in exactly the same neighbouring Score context and matched playback conditions.
6. Reject, revise or freeze one alternative.
7. Preserve the decision and insert the frozen material into Arrangement Editor.

Output: a versioned motif family with source ancestry, transformations, audition context and human selection.

### Workflow B — Sound-object family and orchestration

1. Select a sample or SoundObjectPatch in Library/Sound Object Editor.
2. Inspect source identity, processing identity, source hashes and transient/body/tail/texture layers.
3. Define one bounded processing change.
4. Render a new non-destructive candidate.
5. Compare descriptors and audition the candidate in a musical role/phrase context.
6. Print selected material to a new asset and retain the original and transformation lineage.

Output: related sound-object variants with explicit source/processing identity and a contextual usage record.

### Workflow C — Section development and closure

1. Inspect recent SectionMemory: motif use, density/energy trajectory, unresolved expectations and return opportunities.
2. Choose the next section's musical function and desired continuity/contrast.
3. Generate a small set of rule-based phrase/transition possibilities.
4. Compare them with adjacent phrases in context; inspect what is preserved and changed.
5. Select a transition and ending strategy explicitly.
6. Complete subtraction, invariance, mono/low-volume and ending review in the finishing workflow.

Output: an arrangement with explicit transitions, motif development, ending rationale and recoverable human decisions.

## 6. Research/technology decisions

The technology scan is a gate input, not an adoption decision.

| Candidate                                     | Verified current facts                                                                                                                                                                                                                                                                                                                              | Decision                                                                                                                                                                                              |
| --------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Existing NumPy descriptors and SQLite library | Already implemented in `library/features.py` and `library/store.py`; includes dynamics, spectral and onset descriptors, rhythm summary, source SHA-256, tags and weighted transparent similarity.                                                                                                                                                   | **Keep as baseline.** Improve provenance/versioning and curated evaluation before another dependency.                                                                                                 |
| librosa                                       | PyPI reports 1.0.1 released 12 November 2026, ISC license, Python `>=3.12`, universal wheel. (https://pypi.org/project/librosa/1.0.1/)                                                                                                                                                                                                              | Keep optional. Do not raise the project's Python floor; test the selected librosa versions per supported Python.                                                                                      |
| Essentia                                      | Upstream describes the library as AGPLv3; MTG-created pretrained models are CC BY-NC-SA 4.0 unless a separate proprietary license is obtained. (https://github.com/MTG/essentia/blob/master/Essentia%20Licensing.txt, https://essentia.upf.edu/models.html)                                                                                         | **Do not bundle casually** in the MIT distribution. Evaluate only with explicit legal/license and Windows-wheel review.                                                                               |
| Microsoft CLAP                                | Upstream repository was archived 15 September 2026; its pyproject declares MIT for the code and depends on PyTorch/torchaudio/transformers and other packages. (https://github.com/microsoft/CLAP, https://github.com/microsoft/CLAP/blob/main/pyproject.toml)                                                                                      | Research only. Code license does not settle checkpoint/weights or training-data rights; maintenance state argues against a default dependency.                                                        |
| MERT-v1-330M                                  | Model card lists CC BY-NC 4.0; upstream records 17 March 2023 release, 160K training hours, five-second context and 330M parameters; current model repository lists ~1.26 GB. Usage examples load custom model code with `trust_remote_code=True`. (https://huggingface.co/m-a-p/MERT-v1-330M, https://huggingface.co/m-a-p/MERT-v1-330M/tree/main) | Not a default product dependency. Non-commercial model terms, footprint and custom-code trust boundary make it research-only unless a specific permitted use is established.                          |
| ONNX Runtime                                  | Official Python guide lists CPU release packages for Windows x64 and Linux x64/ARM64, and GPU packages for Windows x64 and Linux. (https://onnxruntime.ai/docs/get-started/with-python)                                                                                                                                                             | Plausible optional inference runtime only after an evaluated model export exists. It does not justify selecting a model. Verify version-specific Python/wheel/license details at implementation time. |

For any future model, keep separate records for code license, weight license, training-data disclosure, model revision/hash, download size, Python/platform wheel compatibility, CPU/GPU/RAM needs, offline operation, inference latency, maintenance and custom-code execution requirements. A model recommendation requires a named problem and a measured win against the transparent baseline.

### Rule-based versus learned baseline

- **Audio material retrieval:** deterministic descriptor distance + user tags + source identity first; learned embeddings only as a separate, visible retrieval signal.
- **Motif recognition:** symbolic Score intervals/rhythm/identity contracts first; audio embeddings are not a substitute for symbolic event semantics.
- **Section planning:** explicit phrase grammar, section memory, expectation and return rules first; do not place a language model in charge of form.
- **Intent authoring:** optional text assistance may draft an editable brief; only validated structured contracts can influence generation.

For embeddings, evaluate precision/recall and ranking stability on a curated library of related variants, same-role/different-source examples and hard negatives. Keep timbre, rhythm, role suitability, source lineage and artistic association distinct. Similarity is not artistic quality.

## 7. M35–M42 revised priority order

### M35 — Baseline Reconciliation and Acceptance Closure (**P0 / blocking**)

Execution order:

1. Diagnose and repair the missing test-suite/CI collection problem. Restore or create meaningful tracked tests; retain a non-zero test collection gate.
2. Create the source-to-consumer-to-test inventory for M27–M34; distinguish source presence, automated coverage, platform verification and human acceptance.
3. Reconcile M27: record the working Generator path; keep event-/pattern-/phrase-/section-local scheduling as a scoped follow-on.
4. Verify M28 phrase candidate edge cases and sound-object-aware transformation integration.
5. Verify M29 Focus/Recede render/MIDI parity and complete listening acceptance.
6. Verify M30 transition/ending consumers and audible behaviour, not only marker persistence.
7. Verify M31 print and source/processing lineage; M32 context/full-FX review; M33 arrangement print/export/reopen.
8. Run target-Windows 30/180-second, 48 kHz performance and Pyo/audio acceptance; record hardware and exact dependency versions.
9. Complete structured human listening for identity, expectation, motif recurrence, masking, negative space, attention, transition, ending, low-volume/mono and finish quality.

No M36 implementation begins until M35 produces a trustworthy automated and human acceptance baseline. M35 itself adds no ML dependency.

### M36 — Creative Proposal Kernel

Start with one phrase-level vertical slice: select a phrase, generate one bounded candidate using an existing M28 transformation, inspect the diff and preserved invariants, audition in identical context, approve/reject, freeze and preserve its decision. Add revision-check and rollback safety around this flow; do not build a general agent framework.

### M37 — Material Intelligence

First version: make the current NumPy descriptor and SQLite similarity pipeline versioned, explainable and better evaluated. Optional local embeddings are a later experiment, only if retrieval materially improves on the descriptor/tag baseline and licensing/packaging gates pass.

### M38 — Hierarchical Creative Director

Extend the actual M27 permission model and M28–M30 musical structures into scheduled event/phrase/section decisions with independent named seed streams, explicit boundaries, hysteresis and memory. Do not claim this exists just because the data model enumerates mutation scales.

### M39 — Experiment Memory

Connect candidate genealogy, matched-context listening, subtraction/invariance, review observations and human decisions. Keep memory project-scoped and inspectable; do not infer a hidden permanent user profile.

### M40 — Audiovisual vertical slice

First cross-modal proof: offline visual-form study from a frozen Score/Arrangement using phrase boundaries, motif return, attention transitions and ending. Preserve Score identity and exact beat semantics; visual frame/timecode lives in a visual-native plan. No live reactive pipeline or generative video dependency.

### M41 — Interactive adapter

Remain conditional on a concrete game/installation/performance runtime and deployment target.

### M42 — Multimodal research

Remain a research gate; advance only where an evaluated rule baseline fails at a named task and model/license/data/platform/human-review evidence is available.

## 8. Workbench/UI decisions

Reuse, connect and progressively enrich the existing pages rather than adding a large generic AI dashboard:

| Existing UI         | Strategic role                                                               |
| ------------------- | ---------------------------------------------------------------------------- |
| Composition Intent  | Artistic question, A/B/C material, anchor, contrast and mutation permissions |
| Library             | Source discovery, tags, measured descriptors and provenance                  |
| Sound Object Editor | Transient/body/tail/texture identity and non-destructive variants            |
| Phrase Workbench    | Motif identity, bounded transformations, contextual A/B and freeze           |
| Attention Map       | Figure/ground, roles, hand-offs, diagnostics and gesture review              |
| Arrangement Editor  | Frozen phrase assembly, cues, undo/history and finishing checklist           |
| Variations          | Candidate genealogy and controlled comparison                                |

Add a contextual intelligence panel inside the selected workflow with three sections: **Observation**, **Proposal**, **Evidence**. Keep detailed hashes, model provenance and technical descriptors behind progressive disclosure. Do not show every metric at once or present a single artistic quality score.

## 9. Risks and unresolved decisions

| Risk / unknown                                       | Required handling                                                                             |
| ---------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| Missing tracked tests                                | M35 blocking; determine if accidental omission/history loss or tests need reconstruction.     |
| M27 mutation-scale ambiguity                         | Distinguish declared scopes from the actual executable adapter.                               |
| Creative graph duplicates domain data                | Keep it reference/lineage-only; native Score/patch/scene objects remain canonical.            |
| Learned similarity confuses timbre with musical role | Separate retrieval dimensions and use hard-negative human-labelled evaluation.                |
| Rejected candidates create unbounded storage         | Define retention, artifact regeneration, export and deletion policy.                          |
| Windows/native dependency breakage                   | Preserve optional extras; verify wheels, native runtime and performance per supported Python. |
| Audiovisual effort dilutes audio work                | M40 gated after audio loop; first study remains offline and deterministic.                    |

Creator decisions not required to start M35: exact Creative Work Graph storage location (project archive, library DB or linked references); preview-artifact retention; whether embeddings require explicit opt-in; target Windows hardware/resource budgets; visual aesthetics and export target for M40. Record these only when the dependent milestone reaches its design gate.

## 10. Review scope and limitations

- Repository, source files, project manifest, milestone/roadmap notes, GitHub Actions workflow definitions, run/job steps and relevant job logs were inspected remotely.
- No local checkout was created; no application code was changed; no pytest suite or desktop app was executed in this review.
- The no-tests finding is based on the recursive tracked Git tree at the audited main SHA and the actual CI logs.
- The M27 path was source-traced through `MainWindow`; other M27–M34 statuses are cross-checked against source modules and the canonical milestone ledger but are not a full call-graph or test audit.
- External technology facts above were checked against upstream/PyPI/model-card documentation on 7 December 2026. Recheck exact model revisions, wheels and licenses when a milestone begins.

## 11. Immediate next implementation slice

**M35-A0 — Restore meaningful test collection and establish CI truth.**

Evidence required before declaring it complete:

- A tracked test tree and explicit test inventory.
- `pytest` collects a non-zero number of tests in every configured Linux Python and Windows job.
- CI runs and reports those tests; no warning-only or zero-test pass can satisfy the gate.
- The M35 status matrix links each claimed behaviour to a source consumer and a real test or clearly labels test coverage missing.
- A clean rerun of main and the strategy PR is available as the new baseline.

After M35-A0, proceed with the remaining M35 source/acceptance audit; do not jump to embeddings or autonomous directing.
