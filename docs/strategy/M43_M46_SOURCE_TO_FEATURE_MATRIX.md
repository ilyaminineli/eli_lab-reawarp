# M43–M46 Source-to-Feature Implementation Matrix

**Repository:** `ilyaminineli/eli_lab-reawarp`  
**Original target:** `strategy/intelligent-creative-lab`  
**Combined preview:** `integration/chemistry-m44-preview`  
**Inspection baseline:** 8 December 2026  
**Status:** Production foundations implemented on strategy/intelligent-creative-lab; provider adoption, live intervention and acceptance gates remain open.

This matrix maps the engineering specification to the code that exists on the target branch. “Reuse” means an implementation seam has been inspected in source; it does not mean the new milestone requirement is already implemented.

## Cross-cutting contracts

| Contract | Existing source | Implementation consequence |
|---|---|---|
| Canonical musical event model | `score/model.py`, `score/events.py`, `score/time.py` | Keep Score authoritative; retain `Fraction` beat values through all symbolic decisions. Do not introduce a replacement PerformanceScore or timeline. |
| Deterministic independent streams | `core/random_streams.py`; `synthesis/sound_object.py:derive_sound_object_seed` | Derive named streams per session/section/role/phrase/operation; never use process-randomized `hash()` or the global RNG. |
| Detached source material | `variations.py:clone_project`, `project_fingerprint`, `VariationBatchService` | Make snapshots/candidates detached; source project, stems and library assets stay immutable. Promotion remains explicit. |
| Phrase identity and candidate checks | `composition/phrases.py` | Extend the current transformation/candidate path; preserve fingerprint staleness checks, event IDs and unrelated-event invariants. |
| Offline rendering/cancellation | `core/engine.py`, `core/project.py`, `export/project_archive.py`, `dsp/feedback_network.py` | Keep DSP/render off the GUI/audio callback; use existing cancellation patterns at bounded render and phrase/section boundaries. |
| Fixed production routing | `fx_routing.py` | Reuse serial role inserts and fixed SPACE/ECHO returns; do not create an arbitrary FX graph. |
| Project and sample provenance | `core/project.py`, `export/project_archive.py`, `library/store.py` | Store references/hashes/operation records in metadata and audio binaries in assets/archive; avoid embedding audio buffers in JSON. |

## M43 — Procedural Sound Objects & Sonic Environments

| Required capability | Existing source / consumer | Exact gap to implement |
|---|---|---|
| Procedural source recipes | `synthesis/sound_object.py`: `SoundObjectSource`, `SoundObjectPatch`, `HybridVoiceRenderer` | Source record has `source_kind` / `source_model`, but no versioned `source_parameters` recipe contract or explicit provider registry. |
| Existing procedural loading | `synthesis/workshop.py:load_sound_object_sources` | Current procedural loading relies on informal source-model branching. Replace with an explicit registry while preserving existing names as aliases; unknown models must fail visibly rather than silently substitute noise. |
| Sound-object editing/printing | `ui/pages/sound_object_editor.py`, `synthesis/workshop.py:print_sound_object_to_asset` | Add registry-backed family/recipe controls and layer audition to the existing editor; retain current save, audition and non-destructive library print route. |
| Layer composition and diagnostics | `HybridVoiceRenderer`, `SoundObjectLayer`, `TransformationRecord` | Reuse for transient/body/tail/texture/voice roles; keep frame alignment, peak/headroom, mono-fold and phase diagnostics. |
| Granular/spectral source processing | `transforms/effects.py`, `transforms/pipeline.py`, `transforms/analysis.py` | Expose reusable source/object operations and bounded scatter/distribution settings only where existing helpers lack them; avoid parallel duplicate processors. |
| Modal/additive source generation | `render_modal_resonator_bank`, `render_additive_partial_voice` in `synthesis/sound_object.py` | Compose richer inharmonic/modal clusters and detuned independent partial movement through these helpers. |
| Feedback ambience | `dsp/feedback_network.py:FeedbackDelayNetwork`, `feedback_delay_network` | Reuse the fixed four-line Hadamard FDN; keep gain at or below 0.98, fixed topology and explicit bounded tails. |
| Asset-derived environments | `SampleLibrary`, Workshop source loading, `HybridVoiceRenderer` | Add immutable source-hash resolution, transform lineage and local-source recipes (kick-to-drone, snare-to-wash, break-to-granular-bed, melody-to-cloud). |
| Schema/migration | `SoundObjectPatch.to_dict/from_dict`, schema v1 | Add sound-object schema v2 with optional JSON-compatible `source_parameters`; explicit v1→v2 migration must retain source hashes, layer IDs, patch IDs and transformation records. |
| Acceptance | Initial M35 sound-object regression only | Add registry validation, deterministic recipe, cancellation, finite output, exact frame/channel count, unknown provider, print immutability, Pyo-absent tests; benchmark 5s/30s at 48 kHz and complete listening comparisons. |

**No Score schema change is required for M43.** Keep ambience as separate aligned stems/specialist render passes and references/settings in current project metadata patterns.

## M44 — Rhythmic Mutation & Break Evolution

| Required capability | Existing source / consumer | Exact gap to implement |
|---|---|---|
| Symbolic event mutations | `score/events.py`, `score/model.py`, `score/time.py` | No dedicated Score-native M44 mutation engine exists. Implement pure operations on detached Scores using exact rational beats. |
| Phrase boundary and identity checks | `composition/phrases.py:PhrasePlan`, `build_phrase_candidate_batch`, `freeze_phrase_candidate` | Extend the existing phrase transformation registry and candidate lifecycle; do not introduce a second candidate store/ID space. |
| Seed streams | `core/random_streams.py` | Name independent streams per role, phrase, operation and candidate so a drum role mutation does not regenerate unrelated roles. |
| Existing audio break operations | `transforms/pipeline.py:apply_break_transforms`; `transforms/effects.py` | Retain the nine stable low-level transform names/API. Add a higher-level bounded recipe planner for selected regions and generations. |
| Transient/slice map | `transforms/analysis.py:detect_transients`, `auto_slice`, `slice_audio` | Treat transient detection as an estimate; keep boundaries/uncertainty and slice map in lineage. |
| Contextual alternatives | `variations.py:VariationBatchService`, matched A/B/listening sets | Attach rhythm candidate lineage to existing candidate/audition services; keep human selection rather than scalar artistic scoring. |
| Symbolic algorithm set | None found in current tree | Implement Euclidean rotate/mutate, explicit deterministic Markov table, bounded probabilistic ratchets, rational polymeter, micro-displacement, cross-rhythm collision rules, fragmentation/dropout and protected anchors. |
| Audio break evolution | Existing pipeline and sample library | Keep distinct from Score operations. Store source/output SHA-256, transform sequence, selected windows, slice map, generation and parent lineage. |
| Acceptance | M28 phrase tests + initial M35 break-pipeline test | Add rational beat, stable identity, lock/anchor, phrase/role isolation, event budget, no-op/duplicate, source immutability and seeded audio equivalence tests; benchmark 4/8/16 bars and 5–15s breaks. |

Candidate operations must declare changed/preserved dimensions and exact targets. Symbolic Score edits must never pretend to modify an imported audio loop, and audio transforms must not claim symbolic event identity.

## M45 — Autonomous Performance Engine

| Required capability | Existing source / consumer | Exact gap to implement |
|---|---|---|
| Initial composition brief and configuration | `composition/brief.py`, `composition/director.py`, `config.py` | Reuse these for user intent and initial structure; compile the four macros to existing validated config fields through a pure bounded adapter. |
| Canonical project generation | `core/engine.py:ReawarpEngine.generate`, `score_generation`, `core/project.py` | Create a new detached output session from a brief; do not introduce a separate event/timeline model. |
| Musical memory | `composition/section_memory.py:SectionMemory`, `ReturnOpportunity` | Reuse as the primary motif/role/expectation memory; do not create a parallel long-term memory store. |
| Phrase development | `composition/phrases.py` | Use bounded candidate batches, fingerprints, freeze/branch and exact phrase scope. |
| Transitions and endings | `composition/transitions.py`, `composition/endings.py:EndingDirector` | Use current transition and ending proposals/compilers for form progression and deliberate closure. |
| Sound-object choices | `synthesis/sound_object.py`, `synthesis/workshop.py` | Add narrow adapters for candidate selection/transformation and preserve object/source lineage. |
| Rhythmic evolution | M44 planned interface | M45 must consume the stable M44 service rather than reimplement symbolic/audio break logic. |
| Detached source-material mode | `variations.py:clone_project`, `project_fingerprint` | Snapshot and fingerprint project/stem inputs; never mutate source; promotion into an existing project requires explicit user action. |
| Performance domain model | None found | Add versioned `PerformanceBrief`, `PerformanceState`, `PerformanceDecision` and `PerformanceRecord` serialization/validation. |
| Director and profiles | Existing composition director is a macro-form planner, not an autonomous performance policy engine | Add deterministic rule-based decision policies for CHAOTIC, ORGANIC, FRACTURED, HYPERACTIVE, HYPNOTIC, ASYMMETRIC, AMBIENT and HYBRID. Profiles must govern decisions, not static genre presets. |
| Runner/checkpointing | `core/engine.py`, `project.py`, `export/project_archive.py`; existing UI workers | Add orchestration only: bounded candidate loop, safe cancellation boundaries, atomic complete checkpoints, project/decision/render provenance. Respect the 180s GenerationConfig limit. |
| Acceptance | Current tests cover deterministic seeds, snapshots, phrase candidates and archive round-trip | Add deterministic director, all profile bounds, locks, source immutability, decision provenance, checkpoint/reopen, cancellation, bounded 30s/180s resource and Pyo-absent tests; human listening is required. |

The director must be pure and deterministic from brief/state/snapshot/version/seed policy. Candidate choice must be inspectable and multi-constraint; a single opaque “musical quality” number is not acceptable.

## M46 — Autonomous Performance Workspace

| Required capability | Existing source / consumer | Exact gap to implement |
|---|---|---|
| Main application/navigation | `ui/main_window.py`, `ui/navigation.py` | Mount a new Performance workspace alongside existing pages; do not replace the Generator, Sound Object, Phrase, Variation or Arrangement workspaces. |
| Existing workspaces | `ui/pages/sound_object_editor.py`, `phrase_workbench.py`, `arrangement_editor.py`, `variations.py`, `attention_map.py` | Launch/reuse existing editors for detailed object/phrase/arrangement work; avoid embedding duplicate editors. |
| Worker/audio preview | `ui/workers.py`, `ui/audio_player.py`, `ui/widgets/audio_preview.py` | Reuse worker/cancel and preview infrastructure; no synthesis in GUI thread or audio callback. |
| Setup/profile/macros | No Performance-specific page or model currently found | Add setup for source mode, eight profiles, tempo, ≤180s duration, seed/title/material reference and four macros (CHAOS/DENSITY/MUTATION/SPACE). |
| Director monitor/timeline | Existing Score, phrase, attention and section-memory records | Render real state and decision records, with provenance/uncertainty labels; do not fabricate activity or visualizer metrics. |
| User intervention | No Performance command set currently found | Implement typed, scoped, recorded commands for role/motif/phrase locks, forced mutations/transitions, return-to-motif, finish/stop/cancel. |
| Review/delivery | Existing preview, candidate comparison, Arrangement Editor, project export | Offer master/stem audition, decision/candidate history and explicit open/save/promote/export actions. |
| Acceptance | Existing Qt smoke test covers current 10 workspaces and desktop surface | Add page signal/state tests, intervention scope, actual runner status, checkpoint resume/cancel, common laptop/high-DPI layout and worker/UI isolation. |

## Sequencing and ownership gates

1. Close M35 first: meaningful tracked tests, non-zero collection, full Linux/Windows CI workflow, honest M27–M34 status and open human/performance acceptance.
2. Implement M43 and stabilize the provider/patch/print API before M44/M45 consume it.
3. Implement M44 with separate symbolic/audio mutation APIs and stabilize them before M45.
4. Implement M45 as a detached deterministic offline runner. Freeze public model/runner API before M46.
5. Implement M46 as a thin Qt view over M45 state/requests.

No FluCoMa, learned rhythm model, network service, or mandatory audio dependency is approved by this scope.
