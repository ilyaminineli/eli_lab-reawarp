# Reawarp — Strategic Roadmap M35–M42

**Successor strategy to the M27–M34 roadmap**
**Planning baseline:** 7 December 2026
**Status:** Proposed milestones. Scope and sequencing must be revalidated against the code at the start of each milestone.

## 1. Purpose and relationship to existing milestones

M27–M34 remain the historical/current milestone family for intent, phrase grammar, perceptual orchestration, transitions/endings, sound objects, critical listening, arrangement and research gates. Do not renumber, erase or retroactively claim those milestones complete.

M35–M42 describe the next strategic layer: first close current acceptance and integration gaps, then build a small inspectable intelligence loop, then prove one cross-modal use case. This roadmap is subordinate to:

- the four IDM guides in docs/guides;
- the existing canonical Score and project/archive contracts;
- docs/MILESTONES.md for actual implementation status;
- docs/strategy/INTELLIGENT_CREATIVE_LAB_VISION.md;
- docs/strategy/INTELLIGENCE_ARCHITECTURE.md.

The new direction is not “add AI everywhere.” It is to make Reawarp better at understanding material relationships, proposing meaningful transformations and preserving creative learning.

## 2. Hard sequencing rules

1. Do not start multimodal model integration before M35 closes the code/status audit and the existing listening/performance gates are planned.
2. Do not build a general autonomous agent. Build a proposal/approval/execute transaction first.
3. Do not put learned models in the deterministic core or mandatory install.
4. Do not replace the canonical Score with a cross-domain graph.
5. Do not ship embeddings before defining source identity, cache keys, model revision, local/offline operation and human review.
6. Do not make a model-generated candidate the active project without explicit approval.
7. Do not use one numerical score to select the best artistic candidate.
8. Every new milestone needs a real creative use case, a smallest vertical slice, target-machine validation and human listening/review.

## 3. Priority overview

| Priority                    | Milestones | Outcome                                                                                |
| --------------------------- | ---------- | -------------------------------------------------------------------------------------- |
| P0 — Trust the baseline     | M35        | Correct status, repaired integrations, documented listening/performance evidence       |
| P1 — Safe intelligence      | M36        | Typed proposal pipeline with preview, approval, execution, provenance and rollback     |
| P1 — Understand material    | M37        | Searchable material descriptors and optional local semantic retrieval                  |
| P2 — Musical agency         | M38        | Hierarchical, identity-aware development planner across event/phrase/section scales    |
| P2 — Learn from experiments | M39        | Candidate experiment history, review retrieval and non-invasive preference evidence    |
| P3 — Cross-modal proof      | M40        | Narrow deterministic audio-to-visual scene mapping and offline render/export           |
| P4 — Interactive systems    | M41        | Separate bounded runtime adapter for installation/game/performance experiments         |
| P4 — Research frontier      | M42        | Carefully gated multimodal generation, active search and adaptive co-creation research |

## 4. M35 — Baseline Reconciliation and Acceptance Closure

**Priority:** P0
**Purpose:** establish a trustworthy baseline before introducing new intelligence.
**Dependencies:** current main branch and M27–M34 code/docs.
**Impact:** Very high.
**Difficulty:** Medium.
**Risk:** Low-to-medium; risk comes from discovering hidden integration and status inconsistencies.

### Scope

- **First: restore meaningful test collection.** The audited main tree contains no tracked `tests/` or `test/` paths, but `pyproject.toml` configures `testpaths = ["tests"]`. Main CI run #556 and strategy PR run #557 fail at pytest's no-files warning, before functional tests run. Restore or reconstruct real tests and keep a non-zero collection requirement.
- Re-audit the latest target branch, real code paths, project fixtures, current CI and platform evidence after test collection is restored.
- Build one source → consumer → test/coverage → platform → human-acceptance matrix for each M27–M34 claim. Source presence, automated coverage and artistic acceptance are separate fields.
- **M27 Generator integration is present.** `CompositionIntentEditor` is mounted in `MainWindow`; generation compiles and passes the brief and bounded-exploration state to `ReawarpEngine.generate`; project metadata can store resolved intent; saved intent is restored on load. Do not rebuild this path.
- Record the remaining M27 boundary: the executable adapter applies permitted `GenerationConfig` fields once per generation. Event/pattern/phrase/section-local scheduled mutations inside an arrangement remain follow-on work.
- Recheck M28 phrase edge cases and sound-object-aware integration; M29 gesture/MIDI parity and figure/ground listening; M30 transition/ending consumers and audible behaviour; M31 object print lineage; M32 full-FX contextual evaluation; M33 arrangement/print suitability.
- Complete or explicitly schedule target-Windows 30/180-second 48 kHz profiling, Pyo listening and structured human music-review sessions.
- Produce a small representative listening/evaluation corpus with source hashes and permission notes.

### Acceptance criteria

- Pytest collects and executes a non-zero, meaningful suite on Linux Python 3.10, 3.11 and 3.12 and Windows Python 3.11. CI records test counts and a successful exit; zero-test success is not accepted.
- One authoritative M27–M34 status table maps each claim to source symbols, actual consumers, test evidence or explicit missing coverage, open work and next action.
- M27's delivered Generator / GenerationConfig path and unimplemented local mutation scheduling are distinguished explicitly.
- Existing project fixtures open without data loss; no schema migration occurs without a fixture and rollback plan.
- Target-Windows performance, Pyo and human-listening status is reported as passed, failed, blocked or not run.
- No new model dependency is introduced as part of this milestone.

### Non-goals

- No new generator family.
- No app rewrite.
- No ML/LLM integration.
- No speculative new FX topology.

## 5. M36 — Creative Proposal Kernel and Approval Transactions

**Priority:** P1
**Purpose:** make intelligence safe and inspectable before it becomes powerful.
**Dependencies:** M35; reuse existing brief, project, variation, Score and provenance models.
**Impact:** Very high.
**Difficulty:** Medium.
**Risk:** Medium; schema and UI transaction boundaries need care.

### Scope

- Start with one phrase-level vertical slice using existing M28 phrase/candidate operations: select a source phrase, generate one bounded transformation candidate, inspect changed/preserved dimensions, audition source and candidate in the same adjacent Score context, record explicit accept/reject, then freeze or branch the accepted result.
- Add only the versioned proposal/validation/revision transaction needed for this slice; reuse existing phrase, candidate, audition and freeze services instead of creating a parallel generator.
- Define versioned proposal, validation report, approved plan, candidate and experiment contracts.
- Create a proposal service that is deterministic/rule-based at first.
- Validate target revision, source identity, mutation permissions, seed policy, allowed fields and resource bounds.
- Show human-readable and machine-readable diffs in the UI.
- Add explicit preview, approve, reject, apply, freeze, branch and restore actions.
- Ensure candidate rendering writes to a new artifact and never modifies source stems or active Score.
- Add provenance for every proposal and decision, including rejected proposals when useful.
- Provide a capability registry with an unavailable state for optional providers.

### Acceptance criteria

- Invalid, stale, unbounded or unauthorized proposals cannot execute.
- Approving one candidate leaves all unrelated Score regions and frozen phrases unchanged.
- Candidate rendering is reproducible under the declared engine/environment contract.
- Rejected proposals and human decisions are preserved in a project experiment log.
- Core generation and existing projects work with all ML providers absent.
- Undo/restore and archive round-trip work.

### Non-goals

- No unconstrained tool-using agent.
- No free-form code execution.
- No automatic edit of the active project.
- No dependency on any particular LLM.

## 6. M37 — Material Intelligence and Semantic Library

**Priority:** P1
**Purpose:** help creators discover and understand material in their own library.
**Dependencies:** M35; preferably the M36 proposal/provenance contracts.
**Impact:** High.
**Difficulty:** Medium-to-high.
**Risk:** Medium due to model runtime, storage, licensing and feature semantics.

### Scope

- Audit existing NumPy descriptors and SQLite weighted similarity in `library/features.py` and `library/store.py` first; do not duplicate current features.
- Standardise/version deterministic descriptors and analysis provenance: source hash, extractor/version, configuration, sample rate/window settings, backend and confidence/limitations.
- Keep tags and human annotations distinct from computed descriptors; show retrieval evidence by dimension.
- Add an optional local audio embedding provider only after a curated evaluation demonstrates improvement over descriptor/tag baselines and license, data, wheel, Python, offline, CPU/GPU and memory requirements are verified.
- Support searches by tags, descriptors, text query (if encoder installed), similarity to selected material and contrastive query pairs.
- Show why a result was retrieved and let the user correct tags/annotations.
- Make indexing cancellable, resumable and non-destructive.

### Acceptance criteria

- Existing library works without model extras.
- Feature extraction is repeatable for a fixed config and records analysis provenance.
- Cache invalidates when source hash, extractor version or configuration changes.
- Semantic results are visibly marked as model-derived with model ID/revision and similarity score; score is not described as artistic quality.
- Human annotations override neither source data nor historical analysis.
- Offline search works after model download; no network access occurs implicitly.
- Target-Windows indexing cost and storage are benchmarked on a representative library.

### Non-goals

- No generative audio model in the default app.
- No external upload of private material.
- No automatic training/fine-tuning on the user's library.
- No mandatory GPU.

### M37 implementation checkpoint — 9 December 2026

**Status: active implementation; not yet accepted as complete.**

The first deterministic vertical slice has landed on `strategy/intelligent-creative-lab`:

- `SampleLibrary.index_file` now records versioned analysis provenance alongside the indexed asset: schema version, extractor identity/version, analysis sample rate, source SHA-256 and active analysis backends.
- Re-indexing reuses a descriptor cache only when the source hash and supported extractor/configuration provenance match. Legacy rows without provenance are re-analysed once.
- Similarity search now returns per-dimension evidence (duration, centroid, flatness, RMS, onset density and tempo) and identifies the result as descriptor proximity, not artistic quality.
- `LibraryAsset` exposes provenance and ephemeral retrieval evidence without changing the existing SQLite asset schema or requiring a model dependency.
- `tests/test_m37_material_intelligence.py` covers provenance persistence, unchanged-source cache reuse, extractor-version invalidation, legacy cache refresh and retrieval evidence.

**CI evidence:** workflow run [#48186566900](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/48186566900) completed successfully. It reports **238 passed** on Python 3.10, 3.11, 3.14 and Windows Python 3.11; Python 3.12 also completed its full regression test step successfully. The later evidence-retention fix is being validated by the follow-up workflow run [#48186619800](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/48186619800).

**Remaining M37 gates:** complete the follow-up matrix; add coverage for indexing a mixed directory and bundled/IRO corpus metadata; make analysis provenance include a fully explicit descriptor configuration contract; expose retrieval evidence in the Library result/detail UI; and benchmark indexing/search costs on a representative Windows sample corpus. Only after those gates should optional local embeddings be evaluated against the deterministic baseline. No embedding model or network requirement is approved by this checkpoint.

---

## 7. M38 — Hierarchical Creative Director and Identity-Aware Development

**Priority:** P2
**Purpose:** evolve the composition system from generation settings into structured development over time.
**Dependencies:** M35, M36; use M28/M29/M30 foundations.
**Impact:** Very high.
**Difficulty:** High.
**Risk:** Medium-to-high because musical usefulness cannot be established by tests alone.

### Scope

- Extend M27 mutation permissions from generation-level fields to explicitly supported event/pattern/phrase/section scales.
- Maintain distinct memory, seed streams, update cadence and decision boundaries per stable role/object/scale.
- Use identity descriptors to protect motif invariants while proposing contrastive changes.
- Plan phrase functions and section development: presentation, continuation, departure, suspension, arrival, interruption, reprise and exit.
- Include pulse/reference policy, expected return, energy/density distinction, foreground/background and negative space.
- Reuse current candidate generation, transition/ending grammar and arrangement objects.
- Support different plans: stable anchor/unstable surface, stable surface/moving anchor, open form, or deliberate anchorlessness.
- Make no-change repetition an explicit valid proposal.

### Acceptance criteria

- Re-generating one role or phrase cannot change frozen or unrelated material.
- Every proposal lists changed and preserved identity dimensions.
- Same brief + same snapshot + same generator + same seed reproduces candidate plans.
- Musical examples demonstrate coherent phrase/section development rather than only more event density.
- Composer can inspect, edit, reject, freeze and branch at every supported scale.
- Human listening sessions assess identity, pacing, surprise, development and negative space.

### Non-goals

- No neural model decides the form.
- No fixed bar-count grammar.
- No universal structure template.
- No automatic “best composition” ranker.

## 8. M39 — Experiment Memory and Critical Review Loop

**Priority:** P2
**Purpose:** turn creative iteration into cumulative, retrievable knowledge.
**Dependencies:** M36; M32/M23 listening and candidate services.
**Impact:** High.
**Difficulty:** Medium.
**Risk:** Medium; avoid overfitting to sparse user ratings.

### Scope

- Unify candidate genealogy, critical listening sessions, A/B contexts, technical diagnostics and human decisions.
- Add experiments with one clearly stated question, a baseline, controlled change, expected observation and review.
- Support role subtraction, invariance probes, counterfactual variants and context-aware listening.
- Add retrieval of prior experiments by material, motif, transformation, question and decision.
- Optionally derive lightweight preference evidence from keep/reject/revise patterns, but show the evidence and allow it to be disabled/reset.
- Keep human notes distinct from model-generated summaries.

### Acceptance criteria

- Experiment records round-trip and point to exact candidate and project revisions.
- A past decision can be reproduced or auditioned from the archived artifacts.
- Blind A/B and context order are recorded without exposing candidate labels during the blind pass.
- No preference model automatically changes generation parameters.
- A composer can export a readable experiment report and continue the work offline.

### Non-goals

- No reinforcement learning from a small number of clicks.
- No opaque user profile.
- No single scalar artistic preference model.
- No automatic deletion of rejected branches.

## 9. M40 — Audiovisual Scene Graph and First Visual Adapter

**Priority:** P3
**Purpose:** prove that Reawarp's identity/phrase/attention concepts can coordinate a second medium.
**Dependencies:** M36 proposal transactions; M38 phrase/motif identity; one concrete visual use case and a chosen export/render target.
**Impact:** High for audiovisual performance/MV work.
**Difficulty:** High.
**Risk:** High; keep this narrow.

### Scope

- First use case: an **offline visual-form study from a frozen Score and Arrangement**. Map selected phrase/section boundaries, motif recurrence, attention hand-offs and the ending into a small deterministic visual scene/clip plan.
- Define only the Creative Work Graph subset required to reference material, identity, role, native temporal span, transformation, candidate and provenance.
- Keep the Score and audio renderer unchanged. Preserve exact beat references in the mapping; let the visual plan own frame-rate/timecode and native visual objects.
- Begin with a static/sequence render or edit-decision artifact, not a live GPU/reactive runtime.
- Map phrase functions and role/attention changes to visual pacing and figure/ground.
- Add artist-editable mappings from sound-object properties (transient, resonance, decay, spatial movement) to visual behaviours.
- Render a deterministic offline visual study or edit decision list before implementing real-time GPU visuals.
- Verify exact alignment against rendered audio and preserve source clip references/hashes.

### Acceptance criteria

- A short audiovisual vertical slice can be reopened and rendered from the saved project.
- Visual changes are traceable to musical phrase/role/gesture refs.
- Audio remains byte-/event-identical when only visual parameters change.
- Same plan and declared renderer version produce the same timing and mapping.
- Human review confirms the result is an intentional audiovisual composition, not an FFT wallpaper.
- No mandatory video-generation model or external service is required.

### Non-goals

- No replacement for the dedicated real-time AV Translator project.
- No general video editor or NLE.
- No video diffusion model in the first slice.
- No forced 3D scene graph.

## 10. M41 — Interactive Scene and Performance Runtime Adapter

**Priority:** P4
**Purpose:** compile a selected authored work into a bounded interactive installation, game-audio or performance system.
**Dependencies:** M40; stable event/scene contracts and a concrete deployment environment.
**Impact:** Potentially high.
**Difficulty:** Very high.
**Risk:** High, especially timing, device, safety and runtime reliability.

### Scope

- Separate offline authoring from runtime execution.
- Compile approved creative plans into bounded state machines and event bindings.
- Define external event sources, clocks, debounce/hysteresis, reset/panic, timeout and resource budgets.
- Keep runtime logic deterministic under a supplied event sequence; adaptive variation must have explicit seed and bounds.
- Provide a safe export format and test harness for runtime replay.
- Integrate with OSC/MIDI/lighting or a game engine only after one concrete target is selected.

### Acceptance criteria

- Same initial state, seed and event stream reproduce the same state/output sequence.
- Invalid or excessive events are handled safely.
- Reset/panic and graceful shutdown are tested.
- Runtime can continue or fail gracefully when an optional model/device is unavailable.
- Offline authored version and interactive runtime version retain shared provenance.

### Non-goals

- No general game engine.
- No arbitrary generated scripts.
- No unbounded real-time model inference.
- No direct hardware control without explicit safety bounds.

## 11. M42 — Multimodal and Adaptive Research Gate

**Priority:** P4 / research-only until evidence supports implementation.
**Purpose:** evaluate advanced models and active-search methods where deterministic/rule-based methods have a demonstrated limitation.
**Dependencies:** a written problem statement, M35–M41 evidence and representative datasets.
**Impact:** Unknown until validated.
**Difficulty:** Very high.
**Risk:** Very high.

### Candidate research

- Cross-modal audio/text/image/video embeddings for material retrieval.
- Audio-conditioned visual generation and visual-conditioned sound-object design.
- Active learning or Bayesian search to select the next useful candidate to audition.
- Evolutionary search with a human-defined objective vector and diversity preservation.
- Artist-specific adaptive systems with explicit user-controlled training data and opt-out.
- Learned audio perception/attention estimates, evaluated against human observations.
- Optional generative audio model as a source-material generator, not as a substitute for Score.

### Acceptance criteria

- A concrete problem cannot be solved adequately with current rules/descriptors.
- A reproducible baseline and representative test set exist.
- Model, weights, licenses, data provenance and hardware needs are verified.
- Model output is optional, inspectable, reversible and never directly mutates the active project.
- Human evaluation demonstrates a useful new capability, not merely novelty.
- Performance and privacy costs are acceptable.

### Non-goals

- No blanket “AI mode”.
- No cloud-first architecture.
- No mandatory fine-tuning.
- No autonomous creative replacement.

## 12. Smallest demonstrable vertical slice

The first useful slice should be audio-only and deliberately modest:

1. Open an existing project with a frozen phrase and identifiable motif.
2. Load a brief that says which motif dimensions must remain unchanged and which may change.
3. Ask for three bounded alternatives testing different transformations.
4. Display each candidate's changed/preserved dimensions, seed, parent revision and expected audition.
5. Render candidates through the existing Score/audio pipeline.
6. Audition each candidate in the same predecessor/successor context with matched loudness.
7. Record a human decision and short note.
8. Freeze or branch the chosen variant.
9. Close and reopen the project; verify the source, candidate and decision lineage.

This proves the core value proposition without requiring a neural model. A local semantic embedding provider can be added later as a distinct optional slice.

## 13. Cross-milestone evidence gates

Before moving from one phase to the next, attach:

- source-code audit and module ownership map;
- schema and migration notes;
- unit/property/regression test results;
- deterministic replay evidence;
- source immutability and provenance evidence;
- target-machine resource measurements;
- sample project and rendered outputs;
- human listening/viewing session report;
- known failures and limitations;
- rollback and disable path.

## 14. Explicitly defer

- General autonomous agents with repository/project write access.
- Opaque full-track music generation replacing Score.
- Real-time audio ML in the audio callback.
- General-purpose DAW/editor conversion.
- Arbitrary DSP/plugin graph before a musical use case.
- Full multimodal graph before the first audio proposal loop.
- Video diffusion, 3D, VR/AR, game runtime and lighting output in parallel.
- Personal preference learning before there are sufficient curated observations and user controls.
- Automatic mixing/mastering claims.
- Any model dependency whose license, weights, platform or privacy conditions are unresolved.

## 15. Strategy metrics

Use engineering/product measures that do not masquerade as artistic quality:

- time from brief to first useful candidate;
- proportion of candidates that are valid under mutation contracts;
- number of unrelated events changed (target zero);
- reproducibility/reopen success;
- number of auditions needed to identify a useful direction;
- user ability to explain the candidate delta;
- percentage of candidate decisions with complete provenance;
- startup, memory, indexing and render costs;
- qualitative human report on identity, surprise, context, pacing and usefulness.

The success criterion is not that the system makes the most music. It is that it makes creative exploration more deliberate, legible, reusable and surprising while leaving artistic decisions with the creator.

## 16. M35 status update — 18 December 2026

**Automated recovery gate: passed on the current strategy branch head.** Commit `42c02d0c7844cc81b1b6064c943db714b3ca9225` has two green branch-head runs: [push #50196329503](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50196329503) and [PR #50196337687](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50196337687). Both completed Linux Python 3.10–3.14 and Windows regression; the configured smoke jobs include non-zero regression, compile, IRO/phrase validation, generation/DSP runners, M25 archive/reopen, routing and desktop/CLI smoke. Windows also passed the M37 corpus benchmark and M25 48 kHz archive/export/reopen check.

The previous 14 December failure (276 collected; 275 passed; one stale 13-vs-14 workspace count assertion) is superseded by subsequent commits and current-head success. Historical Qt worker `Signal source has been deleted` teardown warnings remain an audit lead, not a current red CI result.

**M35 remains open for M35-A1:** target-Windows 30/180-second M25 and M24.5/M24.6 resource profiles, matched-level Pyo and real-material listening, M27–M34 human acceptance and Qt worker lifecycle stress. Do not start M38 or M40 yet. M36/M37 implementation remains bounded by their own explicit completion gates below.

### M35-A1 — desktop reliability and target-system acceptance

1. Audit MainWindow-owned QRunnable references and WorkerSignals ownership until completion.
2. Test close-while-running, cancellation, repeated start/cancel, project replacement and stale completion callbacks; no signal may target a deleted QObject/widget.
3. Run target-Windows 30/180-second 48 kHz generation/archive/reopen with recorded hardware, dependency versions, elapsed time, real-time factor and peak memory.
4. Run target-Windows M24.5/M24.6 30/180-second profiles with bounded tail, CPU and memory evidence.
5. Record matched-level Pyo and M27–M34 listening results separately from automated test evidence.
6. Update the source → consumer → tests → platform → human-acceptance matrix and close each gap explicitly.

## 17. THE UNFIXED alignment and next milestone order — 18 December 2026

THE UNFIXED is now an explicit philosophy reference for Reawarp's creative-intelligence work. Its influence is methodological: separate identity, presentation, perception and representation; prefer creator self-definition; make neutrality plural rather than a midpoint; preserve cultural/contextual limits; and do not force uncertain or conflicting evidence into one label. This does not create gender-coded sound categories or a mandatory ambiguous aesthetic.

### Revised continuation sequence

**M35-A1 — Desktop reliability and target-system acceptance (current gate).** Complete Qt worker lifecycle audit, target-Windows 30/180-second profiling and existing human listening acceptance. No scope expansion until this is recorded.

**M36-A2 — Authorship, Identity and Interpretation Contracts (next design/implementation slice after M35-A1).** Extend the existing M36 proposal kernel rather than create a parallel engine. Add explicit typed distinctions for creator-authored intent, material identity specification, realisation, contextual observation, interpretation, uncertainty and human decision. Unknown/declined are representable; inference cannot overwrite authored fields. Proposals state changed/preserved/uncertain/explicitly-broken dimensions.

**M36-A3 — Persistent Review and Provenance.** Persist accepted and rejected proposal decisions, listening observations and their contexts in project archive round-trip. Keep them detached from any global user profile. Export, inspect and delete controls are required.

**M37-A2 — Contextual Material Retrieval.** Complete mixed-folder/bundled/IRO indexing and expose per-dimension retrieval evidence in the Library UI. Separate creator tags, source metadata, computed descriptors and listener observations. Similarity remains retrieval evidence, never an identity or quality verdict. Keep optional embedding evaluation gated by a curated baseline and local/offline constraints.

**M38 — Hierarchical Creative Director.** Extend creator-authored identity/permission contracts across event, phrase and section scales; support deliberate identity preservation, controlled ambiguity, strong contrast, or intentional identity-breaking as distinct modes. No one-size-fits-all profile.

**M39 — Experiment Memory.** Keep experiment context, candidate genealogy, conflicting observations and human-authored rationale retrievable. No inferred personality/taste profile; retention and deletion are creator-controlled.

**M40 — Audiovisual Scene Adapter.** Maintain separate authored visual intent and measured audio/visual observations. Map exact Score phrases and roles to visual realisations without treating a spectral feature or audience inference as the identity of the work. No replacement of eli_lab AVTranslator.

M41 and M42 remain deployment/research gates. They do not move forward merely because the architecture could support them.

## THE UNFIXED alignment and next milestone order

THE UNFIXED is a governing methodological reference for authorship, identity, presentation, perception and context. The alignment does not prescribe androgyny, ambiguity or a gendered musical aesthetic. Keep creator intent distinct from observations and interpretation; material identity separate from its realisation; preserve unknown/declined states, disagreement and work-specific invariants; allow explicit identity-breaking when the creator intends it; and prohibit personal identity profiling.

The continuation sequence is:

1. **M35-A1 — Desktop reliability and target-system acceptance:** Qt worker lifecycle, target-Windows 30/180-second profiling, and existing human listening gates. This remains the current gate.
2. **M36-A2 — Authorship, Identity and Interpretation Contracts:** extend the existing M36 proposal kernel. Represent creator-authored intent, project-specific identity dimensions, realisation, contextual observations, interpretations, uncertainty and decisions as distinct types. Show changed/preserved/uncertain/explicitly-broken dimensions. Inference cannot overwrite authored fields.
3. **M36-A3 — Persistent Review and Provenance:** persist accepted and rejected proposals, observation context and rationale in project archives; keep records project-scoped with inspect/export/delete controls.
4. **M37-A2 — Contextual Material Retrieval:** complete mixed-folder/bundled/IRO indexing, expose retrieval evidence in the Library UI, and keep creator tags, source metadata, computed descriptors and listener observations distinct. Similarity is not identity or quality.
5. **M38 — Hierarchical Creative Director:** extend authored identity and permission contracts across event/phrase/section levels, including preservation, controlled variation and intentional identity-breaking.
6. **M39 — Experiment Memory:** preserve candidate genealogy, contextual listening, conflicting observations and authored rationale without constructing a personal taste or identity profile.
7. **M40 — Audiovisual Scene Adapter:** keep authored visual intent separate from measured audio/visual observations; map Score phrases and roles to visual realisations without treating spectral features as the identity of the work.

M41 and M42 remain conditional deployment/research gates. None of these updates authorises starting them early.

## 18. M36-A2 — Authorship, Identity and Interpretation Contracts: implementation checkpoint

**Status:** first contract and validation slice implemented on `strategy/intelligent-creative-lab`; full acceptance remains open.

The existing M36 proposal kernel now carries versioned `AuthoredIntent`, `IdentitySpec`, `RealisationSpec`, `ObservationRecord`, `InterpretationRecord` and `DecisionRecord` contracts. It distinguishes specified, unknown, declined and not-applicable values. Identity dimensions are work-specific and have explicit mutation permissions. Candidate validation rejects changes to `preserve` dimensions, records `may_break` as explicitly broken, reports unsupported dimension mappings as uncertain, and leaves authored data untouched by observations or interpretation.

The proposal payload records the four-way identity delta. Execution returns detached provenance; full proposals and decisions are persisted in project metadata by M36-A3, while the Score retains only M28 structural freeze/restore lineage. The M36 test module covers these invariants and contextual provenance. **CI acceptance:** PR workflow [#50317799924](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50317799924) passed on branch head `7c7d8dd3640eaa78cb17158b36c2adba1d700a0e`: Windows regression and Linux Python 3.10/3.11/3.12/3.14 all passed; Python 3.12 reported 286 passing tests.

**Next:** finish regression/CI, then proceed to **M36-A3 — Persistent Review and Provenance**. M36-A3 must persist both accepted and rejected decisions with context, allow inspection/export/deletion, and verify full project-archive round-trip. Do not add a global taste/creator profile, and do not start M37-A2 retrieval UI until the M36 project-history boundary is clear.

### M36-A2 exit checkpoint — 18 December 2026

**Status: implementation and configured CI acceptance passed.** Branch-head PR workflow [#50317799924](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50317799924) completed successfully on `7c7d8dd3640eaa78cb17158b36c2adba1d700a0e`, including Windows regression and Linux Python 3.10, 3.11, 3.12 and 3.14. Python 3.12 reports 286 passed.

Proceed to M36-A3. Do not claim its project-history UI, rejected-decision persistence controls or full archive export/delete acceptance complete until those slices and tests land.

## 19. M36-A3 — Persistent Review and Provenance: implementation checkpoint

**Status:** project-scoped review store, Phrase Workbench approval/rejection/restore wiring, History inspector and archive export implemented; configured CI passed. Manual desktop review remains.

The first A3 slice stores approve/reject decisions, proposal/identity context, validation, caller-supplied listening context and optional execution lineage under `ReawarpProject.metadata["m36_review_log"]`. It uses the existing `project.json` metadata channel and does not mutate the canonical Score or its fingerprint. The service provides list/get/export/delete and links execution to an exact approved review. Duplicate identical decisions are idempotent; stale revisions, mismatched execution and unsupported log schemas are rejected.

Tests cover full project export/reopen, accepted and rejected decisions, execution provenance, Score/project fingerprint stability, detached exports and explicit deletion. Current CI must pass before this slice is considered verified.

**Remaining A3 acceptance:** manual desktop review of the Workbench and History dialog on target Windows. Automated Qt tests cover the review inspector, JSON export, confirmed deletion, project archive export and reopen. The next feature milestone is M37-A2 contextual retrieval UI, while the separate M35-A1 target-machine/listening gates remain open.

### M36-A3 persistence boundary correction

Full M36 proposal and decision records are now owned solely by `ReawarpProject.metadata["m36_review_log"]`. `CreativeProposalService.apply/restore` return provenance but no longer append the full review to Score metadata. The Score retains only M28 structural phrase freeze/restore lineage. This is required so review deletion does not leave a duplicate full record in Score metadata and review edits do not invalidate musical candidates.

### M36-A3 UI integration checkpoint

The Phrase Workbench now records explicit rejection through `REJECT CANDIDATE`. `FREEZE SELECTED` is the M36 approval + M28 apply path, and `RESTORE BASE` appends restoration provenance to the same approved review lineage. No new workspace, candidate database or Score-level review log is introduced. Context includes the selected audition mode and whether a comparison render was present; it does not claim a level-matched listening outcome unless the workflow can verify it.

New UI regression: `tests/test_m36_review_workbench_ui.py`. Branch-head regression, end-to-end desktop render/save/reopen, and visible review export/delete inspector are still open.

## 20. M36-A3 acceptance and M37-A2 handoff — 18 December 2026

M36-A3's project-scoped review store and UI integration have passed the configured branch-head matrix. PR workflow [#50323317442](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50323317442) passed Windows regression and Linux Python 3.10/3.11/3.12/3.14, each reporting 293 passed tests. It also completed the configured M25 archive/export/reopen, DSP, routing, IRO/catalog, CLI and desktop smoke steps.

The new project Review History dialog provides inspection, JSON export, explicit per-review deletion and background Reawarp project archive export. A round-trip regression reopens the resulting archive and confirms that deleted history remains deleted. Manual desktop acceptance on the target Windows environment is still recommended.

### M37-A1 reliability correction

SampleLibrary now accepts instance-local analyzer, provenance-provider and IRO-manifest-loader dependencies. M37 tests use these injections instead of monkeypatching module-wide functions that can also be observed by a concurrently running MainWindow corpus-index worker. This removes the race behind the Windows-only bundled-file call-counter failures without weakening descriptor-cache assertions or archive validation.

### M37-A2 — next implementation slice

Expose descriptor retrieval evidence in the existing Library UI: show why a material was retrieved (per-dimension differences, reference asset and descriptor-method provenance), keep creator tags separate from computed features, and make clear that descriptor proximity is not artistic quality or identity. Complete mixed-folder/bundled/IRO acceptance before evaluating optional local embeddings.

M35-A1's 30/180-second target-Windows profiling and M27–M34 listening acceptance remain separate external gates; their status is not changed by M36 CI.

## M35-A1 implementation checkpoint — 18 December 2026

**Status:** automated shutdown-safety slice passed; target-machine/perceptual gates remain open.

The current strategy head `3f4da4216786ce31afd64f0422c5888360f2f65d` replaces the static Library auto-index callback with a MainWindow-owned single-shot timer stopped by `_shutdown()`. Shutdown now covers all 17 MainWindow-owned cancellable worker slots, requests cancellation, clears queued work, waits for active jobs, and releases worker references only after the pool drains. The generator-preview epoch is invalidated while preserving the worker reference through shutdown. The LibraryPage's own non-cancellable RenderWorker is not part of that 17-slot list; the global thread-pool drain still waits for it.

New regressions in `tests/test_worker_shutdown.py` cover all worker slots, the timer, a real active phrase worker and pool drain.

**Acceptance evidence:** [push #50325691797](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325691797) and [PR #50325705715](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325705715) both passed. Windows and Linux Python 3.10/3.11/3.12/3.14 each report **298 passed**. No Qt signal-deletion, cross-thread timer, fatal Python or segmentation-fault messages were present in the five job logs.

**Still open:** 30/180-second target-Windows M25 and M24.5/M24.6 profiles; Pyo listening; manual close/cancel/restart/project-switch checks; M27–M34 human listening acceptance. The current 5-second CI smoke is not long-run target-machine evidence. M35-A1 remains the active reliability/acceptance gate.

## M37-A2 implementation checkpoint — contextual retrieval evidence

The Library UI now exposes the complete deterministic retrieval explanation: source/index tags, manifest metadata, retrieval method and reference asset, similarity/distance, per-dimension deltas, computed descriptors, decoder/resampler provenance and extractor/config provenance. Initial selection refresh and empty-result stale-evidence clearing are covered by UI tests.

**CI evidence:** the same successful branch-head workflows #50325691797 and #50325705715 passed all five matrix jobs, each reporting 298 tests. M37-A2's UI evidence slice is implemented and verified; the broader M37 milestone is not yet closed.

### Next: M37-A3 — Corpus Payload Availability and Integrity

The Windows benchmark found 94/94 discovered playable audio files indexed, but 206 IRO manifest records without corresponding WAV payloads in the GitHub-tracked tree. The `.gitignore` includes a global `*.wav` rule, so the payloads may be distributed outside the repository or intentionally local. Do not silently reinterpret metadata-only records as available audio.

M37-A3 should:

- report manifest records, payloads available, payloads missing, records with expected SHA-256, records without hashes and actual indexing errors separately;
- keep manifest metadata searchable while marking missing WAV entries unavailable for audition/render;
- preserve source hashes and never substitute another sample;
- clarify the supported local/release asset distribution before considering any change to `.gitignore`;
- keep benchmark success tied to complete indexing of actually discovered playable files, while clearly reporting unavailable manifest payloads as a separate limitation.

Only after this integrity/reporting slice and a curated retrieval baseline should optional local embeddings be considered. No embedding runtime or network dependency is approved by this checkpoint.

## 21. M35-A1 worker shutdown and M37-A2 Library evidence — acceptance update

**Verified branch head:** `3f4da4216786ce31afd64f0422c5888360f2f65d`  
**PR workflow:** [#50325705715](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325705715) — success  
**Push workflow:** [#50325691797](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325691797) — success

Both branch-head workflows passed Windows and Linux Python 3.10, 3.11, 3.12 and 3.14. Each job reported **298 passed**. The Windows job also completed the configured M37 bundled/IRO material-library benchmark and M25 archive/export/reopen sequence. The Windows log contained no `Signal source has been deleted` or QRunnable teardown warnings.

### M35-A1 — desktop worker lifecycle sub-gate

Delivered and CI-verified:

- The bundled-library indexing delay is now a MainWindow-owned QTimer and is stopped during shutdown.
- Shutdown cancels every MainWindow-owned CancellableRenderWorker, clears queued jobs, waits for active jobs to finish, and only then clears worker references and permits widget/receiver teardown.
- Generator-preview epoch invalidation no longer drops the preview worker's signal carrier before the shared thread pool drains.
- `tests/test_worker_shutdown.py` covers the indexing timer, cancellation of all registered workers, cancellation of an active phrase-audition worker and complete thread-pool drain.
- The current Windows regression log shows no deleted-signal teardown warning.

**Still open in M35-A1:** target-Windows 30/180-second M25 and M24.5/M24.6 resource profiles with recorded budgets; Pyo matched-level listening; historical M27–M34 listening acceptance. The worker shutdown sub-gate is complete, not the entire M35 acceptance programme.

### M37-A2 — contextual retrieval evidence in Library

Delivered and CI-verified in the existing Library workspace; no second search engine or workspace was added.

The selected-asset evidence panel now separates:

- **Index tags and source/manifest metadata** — labelled as index metadata; no claim is made that every tag was authored by the creator.
- **Computed descriptors** — measured audio features and analysis provenance/configuration.
- **Retrieval evidence** — method, reference asset ID, similarity/distance and per-dimension differences.
- **Interpretation limits** — descriptor proximity is not material identity, creator intent or artistic quality.

Ordinary search results do not receive an invented similarity score. Bundled and IRO browsing state their metadata-only limits, and empty result sets clear stale evidence. Offscreen Qt regressions cover the similarity result, ordinary result and empty-state behaviour.

No embedding model, network requirement or quality-ranking model was introduced. Optional local embeddings remain gated by an evaluation against the deterministic descriptor baseline.

### Next gate

M35-A1's external target-machine/listening evidence remains a prerequisite for moving into M38 — Hierarchical Creative Director. Keep local embedding evaluation research-gated until the deterministic retrieval corpus and benchmark evidence are sufficient.

### M37 Windows corpus benchmark — 18 December 2026

Artifact: [reawarp-m37-library-windows-benchmark](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325691797)

Environment: GitHub-hosted Windows 10 runner, Python 3.11.9, NumPy 2.4.6. This is a hosted Windows baseline, not the creator's target workstation.

| Measure                                              |                              Result |
| ---------------------------------------------------- | ----------------------------------: |
| Available bundled audio discovered                   |                                  94 |
| Bundled audio successfully indexed                   |                             94 / 94 |
| Index errors                                         |                                   0 |
| Indexed role counts                                  | 85 break · 4 hat · 3 kick · 2 snare |
| Index time                                           |                             2.954 s |
| Index throughput                                     |                      31.82 assets/s |
| Temporary SQLite + WAL                               |                     3,407,056 bytes |
| Descriptor similarity search median                  |                            9.883 ms |
| Descriptor similarity search p95 / max               |                           11.123 ms |
| Working set before → after indexing → after search   |             38.3 → 107.3 → 109.5 MB |
| Private bytes before → after indexing → after search |            129.6 → 288.6 → 290.7 MB |

The benchmark used a disposable database, repeated the same descriptor query five times with stable result ordering, and did not modify source audio.

**IRO payload availability is a separate unresolved source-data gate:** the manifest described 206 unique IRO payload paths, but the benchmark checkout found **0 available / 0 indexed / 206 missing**. The manifest metadata is not counted as playable audio. The report includes the missing paths; the actual IRO WAV packs must be restored or mounted at the expected `samples/Iro` roots before any IRO indexing/descriptor benchmark or IRO-based similarity claim can be accepted.

This is not an indexing-code failure: the 94 available bundled files indexed without error. It is also not evidence that IRO packs are corrupt; they were absent from this runner's sample root. Keep the M37 corpus-availability gate open until the expected pack files are present and verified.

## 22. M37 benchmark qualification — IRO source payloads remain unavailable

The latest Windows corpus artifact [#50325691797](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325691797) confirms the deterministic Library baseline on the hosted Windows runner: 94/94 available bundled audio files indexed with zero errors, 31.82 assets/s, temporary SQLite/WAL size 3,407,056 bytes, and 9.883 ms median / 11.123 ms p95 descriptor search over five repeats. The artifact records Windows 10, Python 3.11.9 and NumPy 2.4.6, with private memory rising from 129.6 MB to 288.6 MB after indexing and 290.7 MB after search.

**Important limitation:** the same benchmark reports 206 unique IRO manifest payload paths, **0 available and 206 missing** under the checkout's `samples/Iro` root. Those metadata records are not playable audio and are not indexed. This is a source-data availability gap, not an index failure: all 94 available bundled audio files indexed successfully. Restore/mount and verify the actual IRO payload packs before claiming IRO audio coverage, benchmarking IRO descriptors or using IRO material as a similarity result.

M37-A2 Library evidence UI and its 298-test CI gate are complete. M37 as a whole remains open for IRO payload availability and the optional local-embedding evaluation gate. Do not start M38 while the M35-A1 external acceptance and M37 corpus-availability dependencies remain unresolved.

## 21. M37-A3 implementation and acceptance checkpoint — 18 December 2026

**Status:** IRO payload availability and hash-integrity reporting implemented and branch-head CI-verified; payload distribution itself remains open.

The sample-corpus index distinguishes source manifest records, unique payload paths, available WAV payloads, indexed payloads, missing entries, missing entries with/without expected hashes, present-but-unindexed payloads, hash-verified payloads, hash mismatches, unhashed/unverified entries and hash-read failures. The benchmark includes these as structured data and in its console summary; it exits non-zero for expected-hash mismatches or hash-read failures. The Library completion summary now distinguishes metadata from playable WAV payloads.

**CI:** [push #50327832580](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50327832580) and [PR #50327844149](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50327844149) passed on `6f014f653381fdaf01f9660f12b59509382bbd0a`. Windows and Linux Python 3.10–3.14 each report **301 passed**. No Qt shutdown-warning/segfault signatures were found in the five job logs.

**Windows evidence:** the benchmark indexes all **94/94** playable files with zero file errors. The IRO manifests contain **206 records / 206 unique payload paths**, but **0 WAV payloads are present or indexed** in this checkout. **96** absent payload records carry expected SHA-256; **110** do not. There are zero hash mismatches because there are zero present payloads to check; do not present this as verified IRO audio. Available audio indexing took 3.54 s (26.52 files/s), descriptor search median was 13.0 ms (p95 14.1 ms), and SQLite plus WAL used 3,407,056 bytes.

The global `*.wav` ignore rule means the asset absence may be due to an intentionally separate local/release pack. Do not change ignore rules or commit large audio blindly. Resolve the distribution contract before treating IRO sample payload availability as complete.

### M37-A3 remaining acceptance

1. Decide the intended distribution for each IRO pack: tracked asset, release archive, optional local pack or generated output.
2. Document and test an integrity-checked installation/acquisition path where WAV payloads are expected.
3. Preserve metadata-only states for records without payloads; no implicit sample substitution.
4. Rerun Windows verification with actual available IRO payloads and confirm both expected-hash matches and a deliberately mismatched fixture.
5. Only after the deterministic retrieval baseline and representative corpus are complete should optional embeddings be evaluated. Do not introduce a mandatory model or cloud dependency.

### M35-A1 status remains separate

The current head's 301-test matrix reconfirms the automated worker-shutdown sub-gate. M35-A1 still requires target-Windows 30/180-second 48 kHz M25 profiles, M24.5/M24.6 long-run profiles, Pyo listening, repeatable manual close/cancel/restart/project-switch checks and M27–M34 human listening acceptance. The 5-second CI smoke is not a substitute for those target-machine measurements.

## 22. M35-A1 — target-machine benchmark budget tooling verified — 18 December 2026

M25 now reports generation RTF and full generate/export/reopen RTF. It accepts optional:

- `--max-rss-gb` — process peak resident memory across the run (Windows via PSAPI peak working set; Unix via `resource`);
- `--max-wall-seconds` — complete round-trip wall-time limit applied independently to each requested duration.

No universal threshold is imposed. An unbudgeted run records measurements; a budgeted run serialises configured limits and violations and exits non-zero if any fail. Requesting an RSS budget on a platform without an available measurement also fails closed.

Regression coverage is in `tests/test_m25_benchmark_budgets.py`.

**Acceptance evidence:** [push #50329101113](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50329101113) passed all five jobs. Windows and Linux Python 3.10–3.14 each report **306 passed**; Windows also passed archive/export/reopen and CLI smoke checks. The 5-second M25 fixture is smoke evidence only, not long-run target-device acceptance.

For the target Windows run use:

```powershell
python scripts/benchmark_m25.py --durations 30 180 --sample-rate 48000 --output output/m25-target-windows.json
```

Add the optional resource flags after agreeing target-device limits. Keep the generated JSON report as the M14/M25 acceptance artifact. M35-A1 remains open for those 30/180-second results, M24.5/M24.6 profiling, Pyo audition, manual worker lifecycle checks and M27–M34 human listening.

## 23. M35-A1 — M24.5 / M24.6 long-run profiling tooling

Two target-machine runners now accompany the M25 archive benchmark.

- **M24.5:** `scripts/benchmark_m24_5_sidechain.py` runs the real offline FX routing sidechain path on deterministic kick/ambience stems. It verifies positive gain reduction, immutable detector source, changed target and finite output. It records processing RTF, peak RSS and route diagnostics.
- **M24.6:** `scripts/benchmark_m24_6_feedback_network.py` accepts several durations, configurable bounded tail, optional RSS/processing-time budgets, and records stability/tail diagnostics and processing RTF.
- **Shared budget helper:** `scripts/_common.py::resource_budget_violations` is shared by M25/M24.5/M24.6; an optional wall limit is evaluated independently for each duration, and RSS is measured over the process run.

**CI:** [push #50330686614](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50330686614) and [PR #50330696854](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50330696854) passed. All five jobs report **310 passed** (Windows plus Linux Python 3.10–3.14). No Qt shutdown warning or crash diagnostics appeared in push logs.

### Target-Windows acceptance commands

```powershell
python scripts/benchmark_m24_5_sidechain.py --durations 30 180 --sample-rate 48000 --output output/m24-5-target-windows.json
python scripts/benchmark_m24_6_feedback_network.py --durations 30 180 --sample-rate 48000 --max-tail-seconds 6 --output output/m24-6-target-windows.json
```

The M24.6 command profiles the normal 6-second bounded tail; use another cap only when testing a deliberately different tail policy. Append `--max-rss-gb` and `--max-wall-seconds` after agreeing target hardware budgets. No arbitrary threshold is bundled into the defaults.

These scripts make M24.5/M24.6 target testing reproducible but do not mark either processor accepted. M35-A1 is open until actual target-Windows reports and matched-level Pyo/listening records are attached.

## 24. M24.5 / M24.6 benchmark workflow integration — 18 December 2026

The new DSP profiling runners are now exercised by normal CI:

- Linux Python matrix runs M24.5 sidechain and M24.6 feedback-network 0.15-second fixtures.
- Windows regression runs both M24.5 and M24.6 at 48 kHz.
- M24.6 retains the legacy `--duration` option required by the pre-existing smoke workflow and supports `--durations` for target profiling.

[Push #50331491336](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50331491336) and [PR #50331495968](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50331495968) passed all five jobs on `1afc422b4c2f0adf59ba6cad4e32544f6f4e88b3`; each reports **311 passed**. The short synthetic sidechain fixture reports 11.98 dB max reduction; M24.6 respects its 0.15-second smoke tail cap.

### IRO missing-payload discoverability boundary

Missing IRO payload records remain searchable in the dedicated manifest browser as metadata-only entries. The browser marks them `INDEX ONLY · WAV MISSING`, displays their pack/family/articulation metadata and does not enable preview or send-to-Generator. They are not descriptor-search results in `SampleLibrary.search()` until a corresponding playable WAV is installed and indexed. Do not conflate manifest discoverability with audio retrieval.

These CI checks do not replace target-Windows 30/180-second M24.5/M24.6 profiles or human listening acceptance.

## 25. M37-A3 metadata-only IRO browser acceptance test

The Library IRO manifest browser now has regression coverage for an unavailable WAV entry. The record stays discoverable with `INDEX ONLY · WAV MISSING`, exposes manifest metadata without audio descriptors, clears preview, and refuses send-to-Generator. The test asserts that no `sampleSelected` event is emitted and no substitute audio path is created.

**CI:** [push #50332552603](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50332552603) and [PR #50332565205](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50332565205) passed on `546ae845ac62420ff4f5f832679978a7b7302ae4`; all five jobs report **312 passed**. The remaining 206 WAV payloads are still absent in this checkout. They remain metadata-only and are not indexed or previewable until the expected assets are distributed and integrity-checked.

## 26. M37-A3 — optional local IRO payload install path

The optional local WAV distribution path is implemented in `scripts/install_iro_assets.py`; see [IRO payload distribution](IRO_PAYLOAD_DISTRIBUTION.md).

The tool accepts an explicit local source root containing the four IRO pack directories. It defaults to a dry-run and requires `--install` to copy. It preserves pack-relative paths, checks expected manifest hashes, reports no-hash copies as unverified, refuses conflicting existing destinations and path escapes, and performs no network access. It does not modify `.gitignore` or upload audio into the repository.

Six unit tests cover dry-run, hash-verified and unverified copy, mismatch rejection, no-overwrite conflict, idempotency and traversal protection. Push workflow #50333592183 passed all five jobs; Windows and Linux Python 3.10/3.11/3.12/3.14 regression matrices were green, with 318 tests on Windows and Python 3.11. PR workflow is to be checked before treating the documentation update as branch-head accepted.

This provides a safe local installation mechanism; it does not resolve which optional packs should be distributed by release or shared separately, nor does it turn manifest records without expected hashes into authenticated content.

## 27. M24.5 matched-level A/B listening artifact — 18 December 2026

`scripts/render_m24_5_listening_example.py` now creates a deterministic dry-reference / sidechain-processed listening pair. It mixes the same kick and ambience source stems before and after the real M24.5 routing path; then it RMS-matches the processed mix to the reference and applies a shared safety gain to both only if either would exceed the configured peak ceiling. The JSON report records route settings, RMS values, match gain, common safety gain, peaks and processing time. There is no independent peak normalization or limiter.

**Windows artifact:** [workflow #50334883552](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50334883552), [download the matched-level audio/report artifact](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50334883552/artifacts/17243182548).

The actual exported WAVs were inspected: 48 kHz stereo, 2.8 seconds / 134,400 frames. RMS delta after 24-bit PCM export is ~0.00000014 dB; peaks are 0.801951 (reference) and 0.784495 (processed). The sidechain reports 11.9796 dB maximum and 3.6370 dB mean reduction. All five push and PR jobs passed at 321 tests each (Windows, Python 3.10/3.11/3.12/3.14); no Qt shutdown crash/warning signatures were observed.

This closes the repeatable, matched-level render/export sub-gate only. Human listening remains open. Record whether the kick-to-ambience duck is musically useful, too strong, too slow, or too obvious before changing the route parameters. M35-A1 also remains open for real target-Windows 30/180-second M24.5/M24.6/M25 profiles, Pyo M22/M26 audition, manual worker lifecycle checks and the wider human listening matrix.

## 28. Shared matched-level A/B listening contract for M24.5/M24.6 — 18 December 2026

The shared `scripts/_common.py::match_rms_pair()` helper now handles RMS matching for M24.5 and M24.6. It:

- validates finite mono/stereo buffers and non-zero RMS;
- zero-pads the shorter render so feedback tails remain audible and aligned;
- scales the processed variant to reference RMS;
- applies one common peak-safety gain to both variants (never independent normalisation);
- returns a structured report with RMS, gains, peaks, ceiling and frame count.

The M24.5 renderer uses the same kick/ambience material before and after ducking. The M24.6 renderer pads the dry reference to the full feedback render, including the tail.

**CI:** [push #50335823260](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50335823260) and [PR #50335837599](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50335837599) passed, with **325 passed** in each of Windows and Linux Python 3.10/3.11/3.12/3.14. No Qt deleted-signal, timer-thread, fatal Python or segmentation-fault messages were found.

**Windows A/B artifacts:**

- [M24.5 sidechain pair](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50335823260/artifacts/17242728963) — 48 kHz stereo, 2.8 s, 11.98 dB maximum duck, ~0.00000014 dB exported RMS mismatch.
- [M24.6 feedback pair](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50335823260/artifacts/17242694027) — 48 kHz mono, 4.0238 s including 1.2238 s feedback tail, ~0.000000013 dB exported RMS mismatch.

The files are reproducible and level-matched. They still need a human musical judgement. Record the listening result before changing any detector, attack/release, feedback or wet/dry parameters. Target-Windows 30/180-second benchmarks, Pyo M22/M26 audition, manual worker lifecycle acceptance and the M27–M34 listening matrix remain open.

## 29. M22/M26 — opt-in real-Pyo project audition tooling — 18 December 2026

Added `scripts/render_m22_m26_pyo_audition.py` plus [M22/M26 Pyo audition instructions](../M22_M26_PYO_AUDITION.md).

The command is intentionally separate from portable CI and requires `python -m pip install -e ".[pyo]"`. It preflights the real Pyo and SoundFile modules, loads an exported Reawarp project and its saved FX route/automation, checks that at least one Pyo insert or wet auxiliary route is active, then invokes the actual `render_fx_routing()` Pyo pipeline. It never labels a sidechain-only/NumPy-only pass as a Pyo audition.

It writes an RMS-matched dry-reference / Pyo-routed master pair, dry and processed stems, wet SPACE/ECHO returns, the exact normalized route/automation snapshot and a report of backend versions, active Pyo paths, meters, tails and level matching. The source project is not altered.

Portable tests use a named deterministic stand-in solely to validate that the app calls the Pyo rendering entry point, keeps source stems immutable, generates the expected bundle and refuses a no-Pyo route. This is not a backend-quality test.

**CI:** push [#50338144876](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50338144876) and PR [#50338152559](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50338152559) passed; all five jobs (Windows + Python 3.10/3.11/3.12/3.14) report **328 passed**. CI does not install the optional Pyo backend.

**Next acceptance:** install `.[pyo]` on the target Windows device, run the new tool on a representative M22/M26 project, listen to the matched-level dry/Pyo masters and record the result. Do not close M22/M26 until that real-backend render and human listening have occurred. M35-A1 target-Windows 30/180-second profiles and manual worker lifecycle checks also remain open.
