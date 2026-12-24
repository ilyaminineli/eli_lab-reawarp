# CHEM Rhythm Gesture to Production Workflow

## Purpose

Make selected CHEM-02 polymetric phase-weave and CHEM-03 rupture experiments
available as ordinary, editable Score material. The research workspace remains
detached while auditioning. A commit occurs only after an explicit user action.

## User workflow

1. Generate a phase weave or rupture result and audition it in Rhythm & Rupture.
2. Load a project with an editable M28 PhrasePlan.
3. Choose a non-frozen target phrase.
4. Choose Replace phrase content or Add as a new rhythmic layer.
5. For a weave, choose Before/static or After/phase-weave in the existing audition
   selector; for rupture, commit the generated after-version.
6. Commit. Reawarp maps the event window onto the target phrase span and requests
   a render through the existing production project path.

## Score and arrangement behaviour

- M28 phrase IDs and exact phrase boundaries remain authoritative.
- Imported event onsets and durations are mapped with an exact rational scale.
- Replace swaps the target phrase event references and removes superseded events
  only when no other phrase still references them.
- Layer preserves existing phrase events and adds the imported sequence.
- Imported events get stable IDs derived from the recipe, seed, source data,
  target phrase and import mode. Repeating the same exact import is rejected
  rather than silently duplicating material.
- The Score metadata key reawarp_experimental_material stores algorithm
  identity/version, seed, serialisable recipe, source fingerprint and snapshots,
  source/target windows, mapping scale and applied event snapshot/IDs.
- An active M33 arrangement is updated as a regular arrangement edit, including
  clip event references, audit details and undo/redo snapshots. Frozen clips
  cannot be modified.
- Without M33, the canonical M28 PhrasePlan and Score events are updated directly.
- Both paths request the existing production renderer. The research reference
  audition is not used for committed production audio.

## Scope and safety

The import targets an existing phrase. It does not auto-create phrase
boundaries, move arrangement clips, rewrite the tempo map, alter unrelated
voices, or change a project merely because a comparison was rendered. The user
must explicitly choose the destination and replacement/layer semantics.

For a polymetric weave, the recipe stores the full UI-exposed layer parameters,
root seed, variant, beat window and event budget. For rupture, the versioned
RuptureRecipe and exact source-event snapshot make the transformation
source-bound and reproducible.

## Verification

The chemistry test suite covers exact time mapping, replacement, additive
layering, deterministic event identity, duplicate safety, M33 clip
synchronisation, undo and frozen-clip protection.

## Gesture archive, replay and human review

Each materialised gesture is retained in the Score metadata archive. The archive
tab lists saved gestures, verifies their source/recipe and applied-event
fingerprints, then reconstructs the original event result without mutating the
project. Polymetric results are regenerated from their versioned layer recipe and
seed; rupture results are re-applied from the saved source-event snapshot and
source-bound RuptureRecipe. Unsupported algorithm versions and modified source
or recipe data fail visibly rather than producing a plausible substitute.

A verified archived gesture can be reused in another editable M28 phrase through
the existing explicit replace/layer action. Imported material is re-keyed and
mapped to that phrase's exact rational span. It is not a shortcut that silently
replaces the existing target.

The composer can append a Keep, Reject, Revise or Defer decision with listening
notes. Reviews never delete or rewrite event material. When M33 is active, each
review is recorded as a reversible arrangement audit edit. Keep/reject is a
human decision record, not a quality score or automatic freeze.

This remains the chemistry research-side archive/replay prototype. It does not
introduce a second production candidate database or mutation service; adoption
by the Intelligent Creative Laboratory branch remains subject to its M44
adapter contract.
