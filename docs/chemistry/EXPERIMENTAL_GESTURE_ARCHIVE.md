# CHEM Experimental Gesture Archive

## Role

The Gesture Archive gives CHEM-02 and CHEM-03 experiments durable, inspectable
memory. It is a research-side replay/review facility, not a replacement for the
Intelligent Creative Laboratory production candidate or mutation services.

## Stored material

Each Score metadata record includes material identity, algorithm ID/version,
seed, replace/layer mode, source and target phrase windows, exact beat mapping,
serialisable recipe, source fingerprint, generated-material fingerprint and
the applied event snapshot. Rupture additionally stores its source event
snapshot. New schema-v2 records also fingerprint the mapped Score events.

## Replay contract

- Polymetric weave replay reconstructs the complete PolymetricLayer set and
  rebuilds the static and phase-weave outputs from the recorded seed, rational
  window and event budget.
- Rupture replay restores the source events, parses the original versioned
  RuptureRecipe, then calls the existing source-bound application function.
- Both paths verify the generated output fingerprint, archive identity and
  applied event snapshot.
- Unknown algorithms, unsupported versions, changed recipes and changed source
  material are errors. There is no fallback generator.
- Replay is read-only. The composer must explicitly choose a destination phrase
  and replace/layer operation before reuse.

Schema-v1 material records remain readable; schema-v2 adds an applied-event
fingerprint without changing the Score event model.

## Human review

The archive stores append-only Keep, Reject, Revise and Defer decisions with
freeform notes and revision numbers. A decision never silently removes audio
events. With an M33 arrangement active, each review is included in its reversible
edit history and audit log.

## Production boundary

The chemistry branch owns algorithm prototypes, replay recipes and research
history. The production branch owns validated mutation specs, candidate
staleness/locks, approval transactions and project/archive lifecycle. Do not
import this module into production as a competing candidate store. The later
adapter should consume its verified replay result through the existing M44
service contract.
