# 00 — Master strategic deep analysis

You are conducting a deep strategic and technical analysis of ELI LAB Reawarp.

Repository: https://github.com/ilyaminineli/eli_lab-reawarp
Strategy documents:

- docs/strategy/INTELLIGENT_CREATIVE_LAB_VISION.md
- docs/strategy/INTELLIGENCE_ARCHITECTURE.md
- docs/strategy/ROADMAP_M35_M42.md
  Governing creative references:
- docs/guides/IDM_Field_Guide_for_Composers_Producers_and_Programmers.md
- docs/guides/IDM_Composition_Atlas_Patterns_Phrases_and_Track_Structures.md
- docs/guides/IDM_Sound_Design_Synthesis_and_Hybrid_Sound_Architecture.md
- docs/guides/IDM_Advanced_Composition_and_Generation_Appendix.md

## Mission

Reassess and mature the strategy for Reawarp as an inspectable creative systems laboratory. The near-term product must remain a deep IDM composition, sound-design and arrangement tool. The long-term opportunity is a shared creative substrate for carefully selected audiovisual, motion, interactive, installation and research workflows.

Do not start from a generic AI-product template. The system should help a creator formulate intent, understand material, preserve identity, propose meaningful transformations, compare outcomes, learn from experiments and finish work. It must not replace artistic judgment or the deterministic Score-first audio pipeline.

## Required research procedure

1. Inspect the actual current branch, commit SHA, recent commit history, repository tree, source modules, tracked test paths, fixtures, README, all relevant docs and CI workflows. Verify whether the pytest `testpaths` directory actually exists in the tracked tree.
2. Inspect the latest main and relevant PR Actions runs, including job steps and logs. Distinguish install/compile success from pytest collection, test execution and downstream smoke steps. A no-tests-collected exit is a blocking test-suite/repository-integrity issue, not a passing regression run.
3. Reconstruct an implementation/status matrix. For every claim label it implemented, partial, proposed, research-gated, blocked or human-acceptance-open. Cite file paths, actual consumers/call paths, tracked tests and current CI evidence. Source presence is not proof of end-to-end use or test coverage.
4. Re-read the four IDM guides and derive each proposal from an explicit principle: identity, expectation, nested time, phrase grammar, motif relationships, sound-object identity, perceptual attention, masking, negative space, hierarchy, transformation, listening and closure.
5. Inspect the existing M27–M34 implementation and outstanding acceptance gaps. Trace the actual M27 CompositionIntentEditor → MainWindow → ReawarpEngine.generate path and project metadata save/restore path before proposing more M27 UI/engine integration. Distinguish the delivered GenerationConfig-level adapter from undeveloped local event/pattern/phrase/section mutation scheduling. Do not assume old roadmap summaries are current.
6. Research current primary papers, model cards, open-source repositories, product documentation and creative works. Prefer 2024–2026 sources where relevant. Verify current availability and distinguish publication date, model/release date and event date.
7. For every ML/DSP/software candidate, verify code license separately from weight/model terms, training-data disclosure, platform support, Python compatibility, offline operation, CPU/GPU requirements, wheel availability, maintenance and performance.
8. Compare a rule-based baseline against any learned/LLM approach. Do not recommend a model unless it solves a named problem better than a transparent baseline.
9. Produce an updated proposal with architecture, typed interfaces, data contracts, example workflows, phases, dependencies, tests, risks and non-goals.

## Product/creative questions

- What is Reawarp's distinct creative identity?
- Which capabilities should remain audio-specialist and which truly belong in a domain-neutral core?
- What is the smallest useful Creative Work Graph, and what should remain in native Score/video/motion/runtime data?
- How can the system represent motif and sound-object identity across transformations?
- How can a hierarchical director reason about events, phrases, sections and whole work with memory, hysteresis and deterministic streams?
- How should material analysis combine measurable descriptors, human tags and optional learned embeddings?
- How should candidates support counterfactuals, diversity, controlled experiments and matched-context audition?
- How can creative memory preserve rejected paths and decisions without making an opaque permanent user profile?
- Which one cross-modal use case is worth proving first, and why?
- How does the existing desktop UI expose rich intelligence without overwhelming the creator?

## Safety and engineering constraints

- Preserve the canonical Score and deterministic audio render pipeline.
- Keep NumPy/core operations available without ML extras.
- ML/LLM components are optional, local-first and lazy-loaded.
- Inference returns annotations or proposals, never direct project mutations.
- Any mutation requires explicit user approval, validation, revision check and rollback.
- Preserve source IDs, hashes, frozen candidates and accepted material.
- Never execute generated code.
- Never upload private project/audio/materials without explicit consent.
- Do not add arbitrary routing graphs, live plugin hosting or general DAW features without evidence.
- Objective features support human listening; they never rank artistic quality.
- Cross-domain work must not flatten or replace Score time semantics.

## Required deliverables

A. Executive thesis and product boundary.
B. Repository reality check with evidence paths/symbols/tests.
C. Architecture proposal and dependency map.
D. Data schemas and typed protocol sketches.
E. At least three complete creative workflows with user actions and outputs.
F. Research/technology table with primary sources, dates, licenses, maturity and platform risks.
G. Ranked M35+ milestone plan with acceptance gates, smallest vertical slice and non-goals.
H. UI/workbench concepts tied to real current pages/services.
I. Test plan: deterministic, schema, invariant, regression, perceptual/listening, performance, privacy, reproducibility and round-trip.
J. Risks, unknowns and decisions requiring the creator's confirmation.

## Output discipline

- Be ambitious but evidence-led.
- Distinguish facts, interpretation and proposal.
- Do not repeat old plan content without checking it against the current branch.
- Prefer a small number of high-leverage capabilities over feature volume.
- End with the single best next implementation slice and the exact evidence needed to begin.
