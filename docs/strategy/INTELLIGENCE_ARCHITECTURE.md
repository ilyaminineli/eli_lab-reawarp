# Reawarp — Intelligence Architecture and Engineering Contracts

**Technical companion to the Intelligent Creative Laboratory vision**
**Strategy baseline:** 7 December 2026
**Status:** Proposed architecture. Validate every integration seam against the branch being implemented.

## 1. Architecture rules

1. The deterministic Score-first audio path remains canonical and testable without ML libraries.
2. AI proposes structured plans; deterministic services validate and execute them.
3. A model is an optional analysis or proposal provider, not a source of truth.
4. No model or background agent can write to the project directly.
5. Every applied change is a user-approved, versioned command with a before/after diff and rollback path.
6. Source assets, frozen phrases, project baselines and accepted candidates remain immutable.
7. Every inference result is traceable to exact inputs, provider, model version, settings and confidence.
8. Cross-domain types are introduced only for an actual workflow; the Score is not generalized away.

## 2. Current repository baseline

The main branch inspected for this strategy was at commit 9f0801ed (1 December 2026). The README describes the project as an offline-first deterministic mathematical IDM laboratory with a pipeline:

GenerationConfig → Composition / Role Plan → Score → Dry Stems → FX Routing + Automation → Project Archive + Provenance.

The tree contains clear existing seams including:

- src/reawarp/composition/
- src/reawarp/score/
- src/reawarp/synthesis/
- src/reawarp/transforms/
- src/reawarp/dsp/
- src/reawarp/library/
- src/reawarp/ui/
- src/reawarp/config.py
- src/reawarp/listening.py
- src/reawarp/variations.py
- src/reawarp/fx_routing.py
- src/reawarp/sidechain.py
- project and export modules.

The project uses Python 3.10+, NumPy as the only mandatory runtime dependency, optional extras for audio, analysis, MIDI, theory, soundfont, Pyo and UI, with PySide6/pyqtgraph as the desktop stack.

### Reality-check update — 7 December 2026

The latest source inspection confirms that M27 does have an end-to-end Generator consumer: `CompositionIntentEditor` is mounted in `src/reawarp/ui/main_window.py`, generation compiles the brief and passes it to `ReawarpEngine.generate`, the project-apply path stores resolved intent in metadata, and the load path restores it. The old 26 November note that this consumer was not found is superseded.

The executable M27 adapter remains scoped to permitted `GenerationConfig` fields applied once per generation. The existence of event/pattern/phrase/section scope declarations does not mean those local runtime schedules have been implemented.

A more serious current verification issue is that the audited recursive main tree has no tracked `tests/` or `test/` paths while `pyproject.toml` configures `testpaths = ["tests"]`. Main CI run #556 and strategy PR run #557 both fail at pytest collection with the no-files warning; package installation and `compileall` succeed, but downstream smoke steps are skipped. Do not claim current automated coverage until a meaningful test suite is restored and CI executes it.

The repository does not yet implement the proposed Creative Work Graph, general proposal transaction kernel, semantic embedding service, autonomous creative agent, cross-modal rendering adapter or live installation runtime. Keep those capabilities proposed/research-gated until their milestones pass.

## 3. Layered architecture proposal

### Layer A — Existing deterministic domain engines

Keep the current audio responsibilities in place:

- composition planning and GenerationConfig;
- canonical rational-beat Score and typed automation;
- deterministic seed streams and role planning;
- Score rendering and dry stems;
- sound-object synthesis and transformation;
- fixed/role-aware offline FX routing;
- variation/candidate and arrangement services;
- project archive, sample library and provenance.

Do not allow ML packages into these modules merely to support a new feature.

### Layer B — Creative domain model

Introduce only the minimum shared types needed for intent, proposals and traceability. Initial types can live beside the existing composition/project models and be migrated if/when another domain uses them.

Recommended conceptual objects:

**CreativeBrief**

- id, schema_version, title, question, context, output_targets;
- anchors/material references;
- desired contrasts and development intent;
- constraints, invariants and permission contracts;
- technical delivery requirements;
- authored_by, created_at, revision.

**IdentitySpec**

- object_ref, dimensions, weights or qualitative importance;
- required_invariants, allowed_variations;
- evidence_sources and uncertainty.

**TransformationSpec**

- operation_id, operation_version, target_ref, source_revision;
- parameters, bounds, mutable_fields, preserved_fields;
- scale/scope, seed_policy, expected_effect, risk;
- validation_requirements.

**CandidateRecord**

- id, parent_revision, proposed_plan, deterministic_seed;
- config_delta, changed/preserved dimensions;
- output_artifacts, render_hashes, diagnostics;
- review_context, human_decision and notes.

**ExperimentRecord**

- question/hypothesis, baseline, one or more controlled variants;
- expected observation, method, listening/viewing context;
- result references, observation, decision and lesson.

**ProvenanceRecord**

- source IDs/hashes and asset references;
- engine and schema versions;
- optional model/provider/revision;
- parameters, seeds, machine/runtime summary;
- parent/child lineage and user approvals.

Use explicit schema versions and migration functions. Unknown fields or unsupported versions should fail loudly or load in a safe read-only state; never silently coerce them.

### Layer C — Intelligence services

Define service interfaces independent of a particular LLM or ML runtime.

Suggested Python protocols (illustrative, not an instruction to create all files at once):

    class IntentCompiler(Protocol):
        def compile(self, request: IntentRequest, context: ProjectSnapshot) -> IntentDraft: ...

    class MaterialAnalyzer(Protocol):
        def analyze(self, asset: AssetRef, config: AnalysisConfig) -> AnalysisResult: ...

    class MaterialRetriever(Protocol):
        def search(self, query: MaterialQuery, library: LibrarySnapshot) -> list[MaterialMatch]: ...

    class ProposalPlanner(Protocol):
        def propose(self, brief: CreativeBrief, snapshot: ProjectSnapshot) -> list[Proposal]: ...

    class ProposalValidator(Protocol):
        def validate(self, proposal: Proposal, snapshot: ProjectSnapshot) -> ValidationReport: ...

    class CandidateExecutor(Protocol):
        def render(self, approved_plan: ApprovedPlan, cancellation: CancellationToken) -> CandidateArtifact: ...

    class ReviewRecorder(Protocol):
        def record(self, review: HumanReview, candidate: CandidateRecord) -> ExperimentRecord: ...

The first implementation may be rule-based. Interfaces should not imply that model inference is already available.

### Layer D — Optional inference providers

Create a capability registry rather than importing ML frameworks from core modules.

A provider should declare:

- capability (audio embedding, audio tagging, text interpretation, image embedding, etc.);
- provider name, model ID, exact revision/hash and model-card URL;
- installed/available state and reason if unavailable;
- CPU/GPU device, memory estimates and tested runtime;
- local/offline/network behaviour;
- input/output schema versions;
- license and distribution notes;
- deterministic/reproducible guarantees or explicit nondeterminism caveat.

Providers should be invoked through a bounded worker service, never in the audio callback or GUI thread. Store results in a cache keyed by content hash + model revision + analysis configuration.

### Layer E — Human approval and project commands

All project mutations should pass through typed commands such as:

- ApplyProposal;
- FreezeCandidate;
- BranchFromCandidate;
- RestoreRevision;
- AssignMaterialRole;
- ChangeMutationContract;
- CreateExperiment;
- ApproveCrossModalMapping.

A command carries:

- target object and expected revision;
- validated patch/delta;
- author/approver;
- expected invariants;
- precondition result;
- undo record.

The UI displays a diff and impact explanation. The project service applies the command atomically or rejects it. A proposal can never bypass this boundary.

## 4. Data contracts and example records

The following JSON-like records are illustrative contracts. The exact implementation schema must be selected after inspecting current Pydantic/dataclass conventions and archive migrations.

### Creative brief

    {
      "schema": "reawarp.creative_brief",
      "version": 1,
      "id": "brief.study_001",
      "question": "How far can the percussion fragment mutate while remaining recognisable?",
      "output": {"domain": "audio", "duration_seconds": 90, "sample_rate": 48000},
      "anchors": [{"ref": "motif.kick_fragment", "stability": "high"}],
      "materials": [{"ref": "asset.break_014", "role": "source_material"}],
      "development": {
        "phrase_functions": ["presentation", "departure", "suspension", "return"],
        "contrast_axes": ["articulation", "register", "spatial_width"]
      },
      "constraints": {
        "preserve": ["tempo_map", "anchor_rhythm", "source_identity"],
        "mutable": ["articulation", "register", "spatial_width"],
        "scope": ["phrase"]
      },
      "delivery": {"dry_stems": true, "score": true, "midi": true}
    }

### Proposal with evidence and permissions

    {
      "schema": "reawarp.proposal",
      "version": 1,
      "id": "proposal.003",
      "parent_revision": "project-rev-18",
      "hypothesis": "A register shift and spatial widening will create distance without destroying rhythmic identity.",
      "target": "phrase.04",
      "operations": [
        {"op": "register_shift", "range_semitones": [5, 12]},
        {"op": "spatial_width", "range": [0.2, 0.55]}
      ],
      "must_preserve": ["event_onset_ratios", "anchor_rhythm"],
      "evidence": [
        {"kind": "identity_analysis", "ref": "analysis.20261207.01", "confidence": 0.82}
      ],
      "uncertainties": ["perceptual similarity across register remains a listening question"],
      "seed": 2117,
      "requires_approval": true
    }

### Provenance / review

    {
      "schema": "reawarp.experiment",
      "version": 1,
      "id": "experiment.003",
      "baseline": "project-rev-18",
      "candidate": "candidate.003",
      "inputs_hash": "sha256:...",
      "engine": {"name": "reawarp", "version": "0.x"},
      "method": {"proposal": "proposal.003", "seed": 2117},
      "review": {
        "context": "phrase alone; then predecessor + phrase + successor",
        "level_matched": true,
        "decision": "keep",
        "notes": "Rhythmic identity remains clear; wider image helps the return feel distant."
      }
    }

Avoid embedding audio binaries in experiment records. Reference immutable assets and store integrity hashes.

## 5. Safe proposal-to-render loop

The loop should be a proposal transaction, not an autonomous agent with write access.

    snapshot = project_service.snapshot()
    brief = brief_store.load(project_id)

    proposals = planner.propose(brief, snapshot)
    for proposal in proposals:
        report = validator.validate(proposal, snapshot)
        if not report.valid:
            proposal_store.record_rejected(proposal, report)
            continue
        proposal_store.save(proposal, report)

    # User inspects candidate deltas, evidence, uncertainty and expected audition.
    approved = approval_ui.collect_user_approval(proposal_ids)

    for proposal_id in approved:
        proposal = proposal_store.load(proposal_id)
        assert proposal.parent_revision == project_service.current_revision()
        plan = command_service.compile_approved_plan(proposal, snapshot)
        candidate = deterministic_executor.render(plan, cancellation_token)
        review_context = audition_service.prepare_context(candidate)
        review = human_review_ui.collect(review_context)
        experiment_store.record(candidate, review)

    # Only an explicit Apply/Freeze/Branch action changes the active project.
    # Stale revision or failed invariant => reject and request a new proposal.

The proposal service cannot call project write APIs. The executor writes a new candidate artifact, never overwrites the source. Approval is required separately for selecting or applying the candidate.

## 6. Determinism and AI boundaries

There are several distinct determinism claims and they must not be conflated:

- **Core composition determinism:** same project inputs, generator version, seed streams and declared environment produce the documented equivalent Score/render.
- **ML inference repeatability:** depends on model, runtime, device and kernels; record whether deterministic execution is actually guaranteed.
- **Human review:** inherently not deterministic; record author, context, date and notes.
- **Cross-domain render:** deterministic only within the declared adapter/software/version contract.

For learned models:

- hash model weights and preprocessing configuration;
- cache analysis by asset hash and exact model/runtime identity;
- never overwrite manual tags or descriptors;
- expose confidence and uncertainty;
- support disable/uninstall without breaking core projects;
- keep outputs as annotations/proposals, not mutations;
- record whether network access occurred.

## 7. Domain adapter contract

A future adapter should consume a shared intent/graph reference and produce domain-native plans.

    class DomainAdapter(Protocol):
        domain_id: str
        def validate(self, plan: CreativePlan, context: DomainContext) -> ValidationReport: ...
        def preview(self, plan: CreativePlan, context: DomainContext) -> PreviewArtifact: ...
        def export(self, approved_plan: ApprovedPlan, destination: Path) -> ExportManifest: ...

Audio adapter:

- uses canonical Score and renderers;
- accepts phrase/motif/sound-object plans;
- produces Score changes, dry renders and provenance.

Visual adapter (later):

- consumes motif IDs, phrase spans, role/attention descriptors and approved mappings;
- produces a frame/timecode-based scene or edit plan;
- renders independently of audio synthesis.

Interactive adapter (later):

- compiles a constrained state machine and event bindings;
- must declare runtime clock, event sources, resource budgets, reset/panic and offline fallback;
- must not execute arbitrary model-generated code.

## 8. Integration seams and proposed package boundaries

Start by auditing actual symbols and call paths in:

- composition brief/phrase/motif modules;
- Score model, renderer and automation;
- variation candidate service;
- listening workbench;
- sound-object patch/renderer/resampling;
- sample library descriptors and persistence;
- project loader/archive and provenance;
- GUI page/service patterns.

Possible future package grouping (only when justified):

- intelligence/contracts.py — typed proposals, capability descriptors and schema types;
- intelligence/planning.py — deterministic plan validation and mutation contracts;
- intelligence/providers/ — optional model adapters;
- intelligence/materials/ — descriptor/embedding adapters;
- intelligence/experiments.py — candidate, review and experiment records;
- creative_graph/ — introduced only for cross-domain references;
- adapters/audio/ and adapters/visual/ — domain-specific plan compilers.

Do not create all of these in one refactor. Keep current module ownership stable and migrate incrementally.

## 9. State-of-the-art technology evaluation matrix

Evaluate candidates on: maintenance activity, license of source code, license/terms of weights, training-data disclosure, exact model revision, weights size, CPU performance, Windows wheels, Python compatibility, offline behaviour, batching/cache support, numerical reproducibility and redistribution.

| Capability                     | Candidate family                                    | Initial stance                                                                                 |
| ------------------------------ | --------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Hand-crafted audio descriptors | Existing NumPy/SciPy plus optional librosa adapters | Keep as transparent baseline; audit alignment and feature definitions                          |
| Audio/text retrieval           | CLAP-like models and successor audio encoders       | Optional semantic search; do not interpret cosine similarity as quality                        |
| Model serving                  | ONNX Runtime; optional PyTorch/torchaudio provider  | Benchmark on target Windows hardware before choosing                                           |
| Audio source generation        | Stable Audio Open and other open-weight models      | Research adapter only; review license/weights and use for source material, not canonical Score |
| Sketch-to-sound                | FlashFoley and related work                         | Study interaction speed/control; verify availability and hardware                              |
| Music structure                | ProGress and related hierarchical models            | Study phrase/structure analysis; build rule-based baselines first                              |
| Visual semantics               | CLIP-like image encoders and current video models   | Defer until audio vertical slice and a real AV workflow are proven                             |
| Text intent parsing            | Local or user-selected LLM provider                 | Optional brief drafting and explanation; validate against schema                               |

Do not select a model by benchmark headline alone. Build a reproducible local benchmark with representative Reawarp materials, including short transients, break fragments, noisy/inharmonic sound objects and multi-layer stems.

## 10. Testing and acceptance strategy

### Data and invariants

- schema round-trip and migration fixtures;
- source hash immutability;
- project revision and stale-proposal rejection;
- frozen material unchanged by unrelated regeneration;
- mutation permission enforcement;
- independent random stream/property tests.

### Deterministic generation

- fixed-seed repeated candidate batch equality;
- changing one field/stream does not alter unrelated roles;
- repeat render at declared environments;
- stable Score ordering and archive reopen.

### Analysis/model providers

- offline mode and missing-provider behaviour;
- cache invalidation by content/model/config hash;
- confidence and schema validation;
- deterministic pre/postprocessing test fixtures;
- no model/provider import from core modules.

### Perceptual and human review

- matched loudness and same-context A/B;
- mono and low-level translation;
- subtraction and invariance probes;
- phrase identity and return recognition;
- figure/ground and masking prompts;
- human-authored blind preference sessions where useful;
- preserve disagreement and uncertainty.

### Performance/reliability

- target-Windows 30/180-second generation/archive/render profiles;
- CPU, memory, startup and model-load cost;
- cancellation during analysis/generation/render;
- worker shutdown and stale-result handling;
- no blocking work in GUI or audio callbacks.

### Cross-modal

- synchronisation and timeline conversion;
- identity mapping inspectability;
- stable render from same plan/seed/software contract;
- native-domain export round-trip;
- no silent loss of audio Score semantics.

No automated test can certify artistic quality. A release gate must combine code evidence, performance evidence and documented human creative review.

## 11. Security, privacy and licensing

- Default to local operation and explicit opt-in for network inference.
- Never upload user audio, projects, prompts or notes to a model provider without a clear, separate action.
- Treat imported media and model output as untrusted data.
- Do not execute code emitted by an LLM.
- Apply file-access allowlists and bounded resource policies to any worker.
- Keep user assets referenced or copied according to explicit archive policy; do not silently alter the original library.
- Review code and model-weight licenses separately, plus dataset and output obligations.
- Record model license and terms with each provider entry, and disable distribution when terms are unresolved.

## 12. Architecture acceptance gate

A change is ready only when:

- it solves a named creative problem;
- it reuses canonical Score/audio services where applicable;
- proposed changes are typed, bounded and inspectable;
- source material and accepted baselines remain immutable;
- deterministic replay is defined;
- optional providers fail safely;
- provenance is complete enough to reproduce or explain the result;
- tests cover invariants and round-trip;
- a human can compare the artistic result in context;
- no new abstraction exists only to anticipate hypothetical future domains.

 
## 9. THE UNFIXED alignment — interpretation and authorship contracts

The design principles from THE UNFIXED are applied here as general authorship and epistemic rules, not as a gender-specific musical aesthetic.

- **Authored intent vs inferred observation:** store creator-authored identity/intent separately from system-computed descriptors and listener observations. Never overwrite authored fields with inferred values.
- **Unknown is a first-class value:** unknown, not supplied, not applicable and explicitly declined are distinct states where the workflow needs them. Do not coerce missing identity or intent into a default label.
- **Realisation is not identity:** source material, motif/object identity, role, instrument/patch, processing, spatial presentation and contextual function remain separate references.
- **Observations are contextual:** every perceptual or descriptor observation records method/configuration, context, language or domain where relevant, source revision and limitations. Similarity is not identity; confidence is not correctness.
- **Plural review:** candidate review may retain multiple observations and conflicting notes. A vector of declared dimensions and authored priorities is allowed; one opaque universal quality score is not.
- **Explicitly permitted identity change:** mutation contracts distinguish required invariants, allowed variations, optional dimensions and dimensions the creator has authorised to replace or break.
- **Creator control:** all proposals remain detached, bounded and reversible. No inferred profile or learned preference silently changes generation behaviour.
- **Privacy and retention:** project-scoped memory is opt-in, inspectable, exportable and deletable. No personal identity profiling is permitted.

A provider may return a structured observation with uncertainty and limitations. It may not claim authority over what the work or its creator “really is.”


## Philosophy alignment

The system must distinguish creator-authored intent, material identity, computed observation, contextual interpretation and human decision. Unknown and declined values must not be coerced into guessed labels. Listener and model outputs cannot overwrite creator intent. See [UNFIXED_ALIGNMENT.md](UNFIXED_ALIGNMENT.md) for detailed contracts.
