# CHEM-03 — IDM / Breakcore Rupture Grammar

**Workstream:** chemistry  
**Status:** deterministic research prototype; not production M44 integration

## 1. Musical objective

CHEM-03 is not a request to make every break faster, denser or more random. It studies how a recognisable rhythmic phrase can be interrupted, fragmented, partially erased, momentarily over-articulated and then re-established.

A rupture is a relationship between **what the listener has learned**, **what is interrupted**, and **what returns**. An isolated burst without an established reference is only a cluster of events. A large dropout without a meaningful return is only a hole. The grammar therefore protects identity-bearing events and treats absence as a planned part of the phrase.

The research follows the IDM Composition Atlas:
- irregular bursts are separated by deliberate gaps;
- gaps are part of the motif, not empty leftover time;
- one stable anchor may orient a dense or unstable surface;
- an omission can become a recurring signature;
- ratchets are local gestures, not continuous density increases;
- repetition is retained when it strengthens recognition.

## 2. Implemented prototype

**Module:** src/reawarp/composition/rupture_research.py

The module accepts an immutable sequence of MusicalEvent values and a rational beat window. It produces a serializable RuptureRecipe, then applies that recipe to produce a detached event sequence. It does not modify a Score, active project, sample buffer or source asset.

### Four initial profiles

| Profile | Gesture | Musical purpose |
|---|---|---|
| shatter | An early source event becomes an asymmetric burst; an unprotected middle-late region is removed | Make a known phrase fracture, then leave a readable gap |
| burst_gap | A short irregular burst is followed by an explicit silence window | Make the burst act as a pickup into negative space |
| stutter_return | One source event becomes an uneven ratchet with a velocity contour; a short gap follows | Create a local time fracture and let the established context reassert itself |
| collapse | Non-anchor events are progressively omitted toward the end; the final event in each voice is retained | Make the groove lose parts of itself while leaving a residue |

These are four distinct behaviours, not four density settings.

### Burst versus ratchet

A **burst** is an irregular cluster. Its inter-event gaps are drawn from weighted gap templates, so its internal rhythm is asymmetric.

A **ratchet** subdivides a source gesture using a more regular but still variable set of interval weights. It uses a separate velocity contour so the repeats can decay, swell or reattack instead of becoming identical machine-gun repetitions.

The generated events preserve the parent event's voice, pitch/frequency, channel, tuning and core parameters. New IDs, source_id lineage, seed and chem_rupture metadata make each derived event inspectable.

### Omission and silence

Omission operates on event identity, not on a global random mute probability. A recipe explicitly records:
- event IDs selected for removal;
- protected event IDs;
- intentional silence windows;
- source event selected for burst/ratchet;
- exact rational onset offsets and velocity scales.

Events tagged anchor or protected, or marked with parameters is_anchor / protected, are protected automatically. The caller can add further protected IDs. The collapse profile also retains the last non-protected event in each voice as a terminal residue.

## 3. Determinism, stale-source protection and budgets

The recipe is bound to a SHA-256 fingerprint of all source events whose onset lies inside the target window. If the source phrase changes after planning, applying the recipe fails with a stale-source error.

Every child event receives a deterministic identity and independently derived seed. Recipe serialization retains exact Fraction positions as strings. Generated-event limits are checked before application.

This is a detached research transformation. Production adoption should route it through the canonical M44 Score candidate and transformation registry, with the implementation branch's own invariant and candidate lifecycle checks. Do not introduce a second candidate database or a new project format.

## 4. Suggested listening experiment

Use one 8- or 16-bar source break with an identifiable kick/snare relationship. Keep tempo, sample, gain, effects and surrounding arrangement fixed.

Render a matched set:

1. Source phrase, unchanged.
2. shatter, with one recognizable metric anchor protected.
3. burst_gap, preserving the post-burst return.
4. stutter_return, with the original rhythmic context audible after the ratchet.
5. collapse, retaining the final residue.

Compare at matched playback level and in the same surrounding musical context.

Review questions:
- Can the listener identify the source phrase after the rupture?
- Does the burst sound like a deliberate interruption rather than extra ornamentation?
- Is the gap perceptible as a structural gesture?
- Does the return feel earned and recognisable?
- Does the ratchet have an internal shape, or does it merely sound faster?
- Does collapse leave a meaningful residue?
- Are anchors still doing useful orienting work?
- Does the event count change explain the listening result, or is the perceptual result caused by timing, accent, grouping and absence?

Do not select a winner using event count, entropy or a single scalar quality score. Record the candidate/recipe ID, seed, source fingerprint, playback context and raw listening notes.

## 5. Current limitations

- The profiles currently operate on symbolic MusicalEvent input. They do not yet slice or rewrite imported audio buffers.
- The burst and ratchet interval vocabularies are small fixed grammars. They need curated listening before expansion.
- The silence windows are declared intentions; whether they are perceptually effective depends on the other voices in the arrangement.
- Anchor protection is event-ID/tag based. Automatic motif-identity inference is deferred to CHEM-04.
- The current collapse policy is a controlled thinning experiment, not a learned or adaptive performance director.
- No audio-quality or musical-quality claim is made until rendered examples have been listened to.

## 6. Next CHEM-03 extensions

1. Break genealogy: parent/child region maps for transient slices, using the existing auto_slice and apply_break_transforms pipeline.
2. Recurrence-aware omission: repeat a missing slot every second or fourth phrase so absence itself becomes a learned motif.
3. Fragment reassembly: split a source break into separated clusters, then reassemble only selected fragments.
4. Accent inversion without onset movement: retain the event sequence while changing the listener's expected emphasis.
5. Cross-voice rupture: interrupt one role while another voice completes its phrase, rather than muting the whole scene.
6. Listening examples that compare the source and each recipe in matched context.
