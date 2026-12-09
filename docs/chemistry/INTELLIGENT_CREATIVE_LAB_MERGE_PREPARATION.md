# Chemistry / Intelligent Creative Lab merge preparation

Status: preparation on chemistry only. No merge or rebase has been performed.

## Branch topology checked 2026-12-08

- Common base: c043732818994e1347b64e264c31d7e7624766ea
- strategy/intelligent-creative-lab: 33 commits ahead of the base.
- chemistry: 59 commits ahead of the base.
- Branches are divergent. The only overlapping path in the branch-specific diff is src/reawarp/ui/main_window.py.

## Ownership boundary

Keep M44's mutation contract, candidate validation, registry and service on strategy/intelligent-creative-lab: RhythmMutationSpec, RhythmMutationProvider, RhythmEvolutionRegistry, RhythmEvolutionService and RhythmMutationCandidate.

Keep algorithm implementations and research provenance on chemistry: rhythm_research.py, rupture_research.py, break_genealogy.py, break_lab.py, break_matrix.py, experimental_material.py and the chemistry research/listening workspaces.

Chemistry now exposes duck-typed providers in chemistry_rhythm_providers.py. They implement mutate(score, spec, cancel_event=None) -> Score without importing M44. After merge, register them with register_chemistry_rhythm_providers(registry).

## Provider contract

| Algorithm ID             | Version | Required parameters                                                                          |
| ------------------------ | ------: | -------------------------------------------------------------------------------------------- |
| polymetric_phase_weave   |       1 | layers: serializable PolymetricLayer dictionaries; voice IDs must exactly match target_roles |
| rhythmic_rupture_grammar |       1 | profile: shatter, burst_gap, stutter_return or collapse; optional max_generated_events       |

Both adapters scope changes to the exact M28 phrase and selected roles, honour locked/frozen/protected constraints, preserve out-of-scope events, retain rational timing, respect event budgets, support cancellation and return a detached Score. They do not render or mutate project state.

## Remaining acceptance gap

The strategy branch currently contains an integration test expecting a
source-audio adapter named ChemistryBreakGenealogyProvider, registered with
the existing BreakEvolutionRegistry and translated into the VariationBatch
lifecycle. Chemistry contains the research genealogy engine and listening lab,
but does not yet provide that production adapter. The Score-native adapters
in this preparation do not close that separate audio-to-variation gap.

The strategy branch's newest integration test also expects a shared
chemistry_adapters module and registration function. During integration,
consolidate chemistry_rhythm_providers.py into that production-facing adapter
module (or retain a thin compatibility re-export) rather than maintaining two
independent rupture providers.

## Merge risk and resolution

1. Manually merge src/reawarp/ui/main_window.py. Strategy adds M44/M45 orchestration and performance workspace wiring; chemistry adds M33 gesture materialisation, archive review and research workspaces. Preserve both sets of imports, page registration, signal connections, refresh hooks, worker guards and cleanup paths.
2. Merge src/reawarp/composition/arrangement.py additively. Chemistry adds M33 reversible gesture materialisation and archive review. Preserve those functions alongside strategy-side arrangement additions.
3. Merge src/reawarp/composition/**init**.py exports additively.
4. Merge pyproject.toml CLI entry points and extras; do not overwrite either branch's scripts.
5. Run the full strategy suite and tests/chemistry. The chemistry-only workflow is not a substitute for full CI.

## Recommended integration sequence

1. Create a disposable integration branch from latest strategy/intelligent-creative-lab.
2. Merge chemistry with a normal non-force merge; manually resolve main_window.py and arrangement.py.
3. Register the two chemistry providers in the M44 registry and add service-level tests using RhythmEvolutionService.
4. Verify candidate lineage, phrase membership rebuild, protected IDs, stale source fingerprints, deterministic seeds and event budgets for both algorithms.
5. Run the complete CI matrix before opening or marking the integration PR ready.

## Non-goals

Do not duplicate M44 in chemistry, automatically apply experiments to production, alter unrelated voices/phrases, or merge directly into main during preparation.
