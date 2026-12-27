# M44 Chemistry Integration Preview

**Repository:** `ilyaminineli/eli_lab-reawarp`  
**Disposable branch:** `integration/chemistry-m44-preview`  
**Tested head:** `c80257807873c17f74b79fd9ab03f4ddd6f9f8cd`  
**Chemistry source / PR #34 head:** `e8b00bf3a1125ed9dde2bd71d7e94a4ef1bec432`  
**Production base at preview creation:** `strategy/intelligent-creative-lab` / `24b378e621285882115eaae8204c9391aa8edab6`  
**Validation:** GitHub Actions run `47966954746` — all four jobs passed.

## What the preview demonstrates

The chemistry branch's production-facing adapters are integrated into M44 on this disposable branch. The MainWindow creates the real versioned registries and registers:

- `polymetric_phase_weave@1`
- `rhythmic_rupture_grammar@1`
- `break_fragment_genealogy@1`

The Score path remains Score-native and rational. Protected anchors are included as algorithm context but excluded from the mutable event set; frozen phrase and locked-role checks happen before provider execution. The provider output is detached, constrained to the selected phrase/roles, and the phrase plan is rebuilt so removed/generated events are reflected without dropping untouched roles.

Validated Score proposals are bridged into standard M28 `PhraseCandidateBatch` objects. The M28 selection/freeze path preserves the candidate ID, transformation, recipe, seed and changed/preserved lineage; the integration test freezes the rupture candidate and checks that the protected anchor and untouched kick role survive.

The audio path wraps chemistry's `analyze_break_genealogy` → `plan_fragment_reassembly` → `apply_fragment_reassembly` sequence. M44 maps each render placement separately (so repeated uses of one fragment keep distinct placement IDs), carries the source genealogy, research recipe and ancestry into diagnostics, and validates frame/channel shape, finite samples, source windows, output budget and source fingerprint. The candidate audio buffer is copied and read-only after its output hash is verified.

Validated break results enter the existing M23 variation lifecycle. The bridge clones the base project, changes only the chosen stem region, records chemistry recipe/placement/source/output lineage in the ordinary `VariationCandidateRecord`, and rejects stale source regions. The source project remains unchanged; the candidate is not auto-selected or promoted.

## Desktop merge resolution

The preview includes both branches' desktop functionality without dropping the production Performance workspace:

| Workspace              | Index |
| ---------------------- | ----: |
| Autonomous Performance |    10 |
| Break Listening Lab    |    11 |
| Rhythm & Rupture       |    12 |

The chemistry research material-commit and human-review signals are bridged to the current M28/M33 project services. M44 candidate creation methods publish Score results to Phrase Workbench/Arrangement and break results to the Variation Browser. The research pages and candidate lifecycle are additive; the Generator, Score, Arrangement and Performance pages remain present.

## Validation evidence

GitHub Actions run [47966954746](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/47966954746) completed successfully:

| Job                              | Result | Regression tests |
| -------------------------------- | ------ | ---------------: |
| Python 3.10 smoke                | Passed |       185 passed |
| Python 3.11 smoke                | Passed |       185 passed |
| Python 3.12 smoke                | Passed |       185 passed |
| Windows regression (Python 3.11) | Passed |       185 passed |

The smoke checks also mounted all 13 workspaces, verified both chemistry research pages, kept Performance start disabled without a CHEM-07 policy, and passed the existing no-Pyo/FX/Score desktop checks.

Chemistry's own workflow run [47966690260](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/47966690260) also passed after the adapter and protected-anchor updates.

## What this does not prove

- It does not establish subjective musical quality. Matched-level listening acceptance remains a human gate.
- It does not include Windows target-hardware stress/latency benchmarks for 4/8/16-bar or 5–15-second break work.
- It does not implement/register CHEM-07 autonomous behaviour profiles. Performance remains correctly disabled without a policy provider and executable operation set.
- It does not resolve the GitHub PR merge state. PR #34 remains open and GitHub reports a MainWindow conflict (`mergeable_state=dirty`).
- It does not move this integration into the production strategy branch or main.

## Branch discipline

This branch is a disposable merge/validation preview. PR #34 still targets `strategy/intelligent-creative-lab`; the live `chemistry`, `strategy/intelligent-creative-lab` and `main` refs have not been advanced by this preview. Review the two-parent merge and MainWindow resolution before deciding whether to update PR #34 or create a separate integration PR.
