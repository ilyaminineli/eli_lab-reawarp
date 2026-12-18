# M35 Baseline Recovery — 8 December 2026

**Branch:** `strategy/intelligent-creative-lab`  
**Baseline inspected:** `c043732818994e1347b64e264c31d7e7624766ea`  
**Latest recovery commit at report time:** `9101aaa8000831deb0ac619e33be64d516fe73fe`  
**Status:** Partial recovery; M35 is not yet closed.

## 1. Executive result

The initial branch audit confirmed the CI collection defect recorded on 7 December: `pyproject.toml` configured `testpaths = ["tests"]`, but the tracked tree contained no `tests/` directory. The initial workflow therefore stopped at pytest collection with exit code 5 and did not execute regression tests or downstream audio smoke checks.

The first recovery commit, `cdce8ee585fbe68b6ab9b5dba23f09606f09973b`, added a focused, tracked 10-test regression suite. In the resulting Linux Python 3.10 and 3.11 jobs:

- package installation and `compileall` passed;
- pytest collected and passed **10 tests**;
- IRO catalog and phrase-grammar validation passed;
- the workflow then failed because it invoked `scripts/benchmark_generation.py`, which was absent.

The failure was not hidden by making zero tests acceptable. The next source audit found that all **12 benchmark/listening script entry points** referenced by the workflow were absent from the repository. Commit `9101aaa8000831deb0ac619e33be64d516fe73fe` restores those runners around the existing generation, DSP and archive APIs. The new matrix triggered by that commit must finish successfully before M35-A0 can be accepted.

**Current decision:** meaningful test collection is restored and verified on two Linux interpreters. Full CI/workflow recovery is still pending; this document does not claim M35 closure.

## 2. Branch and repository integrity

- All recovery work was applied to `strategy/intelligent-creative-lab` using a fast-forward ref update with an expected-head check.
- The strategy branch remains associated with PR #33.
- No commit, ref update, merge or file edit was made on `main`.
- Existing source modules and project schemas were not rewritten as part of baseline recovery.
- FluCoMa was not installed or introduced. Runtime dependencies remain unchanged.

## 3. Restored regression tests

| File                                         | Coverage                                                                                                                 |
| -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `tests/conftest.py`                          | Small, aligned, exportable project fixture                                                                               |
| `tests/test_score_contracts.py`              | Rational-beat Score round trip, duplicate event identity rejection, independent deterministic random streams             |
| `tests/test_break_pipeline.py`               | Deterministic dropout, float32/shape/finite output, source-buffer immutability, unknown-transform rejection              |
| `tests/test_sound_object_contracts.py`       | Legacy v1 SoundObjectPatch loading, procedural modal rendering, deterministic rerender, source and identity preservation |
| `tests/test_phrase_candidate_contracts.py`   | Deterministic M28 candidate batches, target-phrase-only freeze, unrelated event invariance, stale candidate rejection    |
| `tests/test_project_archive_contracts.py`    | Project export, manifest presence, archive reopen, Score and aligned stem round trip, source fingerprint preservation    |
| `tests/test_variation_snapshot_contracts.py` | Detached read-only project clone and source fingerprint preservation                                                     |

These tests exercise existing contracts; they do not claim coverage of every M27–M34 feature or certify musical quality.

## 4. Workflow runner recovery

The current workflow references the following scripts. They were all absent in the initial branch tree and were restored in `9101aaa`.

| Runner                                                                      | Existing API exercised                                                              |
| --------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| `benchmark_generation.py`                                                   | `GenerationConfig`, `ReawarpEngine.generate`, finite/aligned stems                  |
| `benchmark_m24_convolution.py` / `render_m24_1_listening_example.py`        | `design_resonant_ir`, `convolve_partitioned`                                        |
| `benchmark_m24_2_spectral_delay.py` / `render_m24_2_listening_example.py`   | `spectral_delay`, bounded spectral feedback/tail                                    |
| `benchmark_m24_3_cross_synthesis.py` / `render_m24_3_listening_example.py`  | `vocoder`                                                                           |
| `benchmark_m24_4_nonlinear.py` / `render_m24_4_listening_example.py`        | `oversampled_waveshaper`                                                            |
| `benchmark_m24_6_feedback_network.py` / `render_m24_6_listening_example.py` | Fixed four-line `feedback_delay_network`, gain/stability/tail limits                |
| `benchmark_m25.py`                                                          | Generation at 48 kHz, project export, manifest validation and `ReawarpProject.load` |

`scripts/_common.py` provides deterministic synthetic input, environment metadata, timing and JSON report writing. The runners use existing NumPy-first processors; no new mandatory dependency is introduced. Rendered examples are reproducible test material for listening, not proof that a musical improvement has been heard or accepted.

## 5. M27–M34 implementation/status reconciliation

| Milestone                                          | Source-backed implementation state                                                                                                                                                                                                  | Verification and remaining acceptance                                                                                                                                                                   |
| -------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| M27 — Artistic intent and mutation contracts       | Implemented Generator/GenerationConfig path. `CompositionIntentEditor` is mounted by `MainWindow`; the brief is passed into `ReawarpEngine.generate`; resolved intent is saved and restored through project metadata.               | The executable adapter mutates permitted `GenerationConfig` fields once per generation. It does **not** schedule repeated event/pattern/phrase/section-local mutations.                                 |
| M28 — Phrase grammar and frozen candidates         | Core Score-native phrase/motif records, deterministic candidate batches, context IDs, freeze/branch/restore and Workbench exist in `composition/phrases.py` and `ui/pages/phrase_workbench.py`.                                     | Basic reproducibility, stale revision and phrase isolation are covered by the restored suite. Broader edge cases, sound-object-aware phrase transformations and human listening acceptance remain open. |
| M29 — Perceptual orchestration and attention       | Attention/intent records and UI exist in `score/attention.py`, `score/orchestration_intent.py`, and `ui/pages/attention_map.py`; Focus/Recede gestures and MIDI export are described in the milestone ledger.                       | Render/MIDI parity and figure/ground listening acceptance remain open; current presence does not imply an end-to-end acceptance pass.                                                                   |
| M30 — Transition, section memory and endings       | Versioned transition plans/actuation, bounded immutable `SectionMemory`, return opportunities and `EndingDirector` exist in `composition/transitions.py`, `section_memory.py` and `endings.py`.                                     | Verify real consumers and audible transition/ending behaviour. Human listening sign-off remains open.                                                                                                   |
| M31 — Sound-object workshop and lineage            | Versioned v1 `SoundObjectPatch`, separate source/processing identity, layered `HybridVoiceRenderer`, modal/additive helpers, Workshop and non-destructive print lineage exist.                                                      | Legacy v1 compatibility and deterministic procedural rendering now have initial regression coverage. Broader print/source lineage and listening acceptance remain open.                                 |
| M32 — Critical listening and contextual evaluation | Context auditions, subtraction/invariance probes, review history, diagnostics and report generation are recorded in the milestone ledger and listening implementation.                                                              | Full-FX contextual evaluation and human listening acceptance remain open.                                                                                                                               |
| M33 — Arrangement and print-to-track               | Score-native arrangement clips, move/duplicate/trim/reorder/mute/layer exchange, candidate replacement, freeze/branch, cue editing and dry print/export exist in `composition/arrangement.py` and `ui/pages/arrangement_editor.py`. | Print suitability, export/reopen edge cases and human finishing acceptance remain open.                                                                                                                 |
| M34 — Audio-conditioned composition / advanced DSP | Research gate only; current decision defers time-varying audio-conditioned composition absent a concrete real-material case and matched listening evidence.                                                                         | No production feature approved. Keep it deferred; do not infer approval from the presence of M24 DSP reference processors.                                                                              |

Status distinctions are deliberate: source presence, automated test evidence, platform CI, target-machine performance and human listening acceptance are separate claims.

## 6. M35-A0 exit conditions

M35-A0 is accepted only when all are true:

1. Tracked tests are collected and executed with a non-zero count.
2. Linux Python 3.10–3.12 and Windows Python 3.11 jobs pass compile, regression and the configured workflow smoke sequence.
3. Benchmark and listening runner commands execute and produce the expected artifacts.
4. The 48 kHz M25 archive export/manifest/reopen smoke passes.
5. Optional-Pyo absence does not prevent the native workflows exercised by CI.
6. Test failures and remaining platform/listening/performance gaps are recorded without being converted into false “implemented” claims.

The 30/180-second target-Windows performance measurements and human listening sign-offs required by the wider M35/M27–M34 reconciliation remain separate work; this recovery does not claim they are complete.

## 7. Commits

- `cdce8ee` — `M35: restore meaningful regression test collection`
- `9101aaa` — `M35: restore generation and DSP smoke runners`

**CI run for the first recovery commit:** [47951111942](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/47951111942).  
The matrix for `9101aaa` is the acceptance source for the runner recovery; update this report with its final result before marking M35-A0 closed.

 
## 8. CI recovery closure update — 18 December 2026

The branch-head workflow matrix is now green. Current strategy HEAD is `42c02d0c7844cc81b1b6064c943db714b3ca9225`.

- [Push workflow #50196329503](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50196329503): success.
- [PR workflow #50196337687](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50196337687): success.

Both completed Windows regression and Linux Python 3.10/3.11/3.12/3.14 smoke matrices successfully. The jobs include non-zero regression collection, compile, IRO/phrase validation, benchmark/listening artifact generation, M25 archive/export/reopen, routing and CLI/desktop smoke. Windows also completed the M37 library benchmark and archive/export/reopen check.

**M35-A0 decision:** close the automated repository/CI recovery sub-gate. The M35 milestone as a whole remains open because target-Windows 30/180-second resource profiling, M24.5/M24.6 profiling/listening, matched-level Pyo listening and M27–M34 human acceptance are not evidenced by these workflows.

The older failing workflow #49420643061 is historical. It collected 276 tests and had one stale UI workspace count assertion (275 passed); later current-head workflows passed. The old log also emitted Qt worker `Signal source has been deleted` teardown warnings. Keep a dedicated worker lifecycle audit in M35 rather than treating those old log warnings as a current CI failure or suppressing them.

### Next M35 sub-stage: M35-A1 — Qt worker lifecycle and target-machine acceptance

- Inventory every MainWindow-owned worker and its signal/receiver lifetime.
- Exercise close-while-running, cancellation, repeated start/cancel, project switch during render and stale-result delivery.
- Keep QObject/widget callbacks on the GUI thread and make stale/closed-owner results harmless.
- Test worker ownership until finished; do not delete signal carriers before QRunnable completion.
- Run target-Windows 30/180-second M25 and M24.5/M24.6 profiles with explicit resource budgets.
- Attach matched-level listening notes and the source-to-consumer acceptance matrix before M35 is closed.


## 9. M35-A1 shutdown-safety implementation checkpoint — 18 December 2026

**Status:** first automated desktop-shutdown reliability slice implemented and CI-verified; M35-A1 remains open for target-machine and listening acceptance.

The MainWindow lifecycle changes on strategy head `3f4da4216786ce31afd64f0422c5888360f2f65d` address the background-index/shutdown race seen in earlier runs:

- Replaced the unowned static `QTimer.singleShot(500, ...)` that auto-started Library corpus indexing with a MainWindow-owned single-shot `QTimer`. `_shutdown()` stops it before the window and Library page are torn down.
- Expanded the shutdown inventory to all **17** MainWindow-owned `CancellableRenderWorker` slots, including M44 auto-generation, Performance, M33 print, Phrase Workbench and Sound Object work.
- Invalidated pending generator-preview requests without clearing the preview worker reference early. Every worker is retained, cancellation is requested, queued work is cleared, active work is drained with `QThreadPool.waitForDone()`, and references are released only after the pool has stopped.
- Added `tests/test_worker_shutdown.py`: one test covers timer stop and cancellation/clearing of all 17 worker slots; another starts a real phrase-audition worker and verifies cancellation is observed and the pool drains before close completes.

**CI evidence:**

- [Push workflow #50325691797](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325691797) — success on the current head.
- [PR workflow #50325705715](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325705715) — success on the same head.
- Windows regression and Linux Python 3.10, 3.11, 3.12 and 3.14 each report **298 passed**.
- The five job logs contain no `Signal source has been deleted`, `QBasicTimer::stop`, fatal Python error or segmentation-fault messages.

This closes the initial **automated shutdown regression sub-gate**, not the whole M35-A1 milestone. The CI benchmark remains a short smoke workload. Still required:

1. Target-Windows 30/180-second 48 kHz M25 generate/export/reopen profiles with hardware, Python/NumPy/SciPy versions, wall time, real-time factor, peak memory and explicit budgets.
2. Target-Windows 30/180-second M24.5/M24.6 processing profiles with bounded CPU, memory and tail evidence.
3. Matched-level Pyo audition of M22/M26 routes, sends, returns, mixes and exports.
4. Human listening/acceptance records for M15, M18–M24 and M28–M33.
5. Manual repeatable desktop checks for close-while-running, cancel/restart, project switch during render and stale-result handling.

The background indexer owned by LibraryPage is a non-cancellable `RenderWorker`; it is not included in the 17-slot cancellable inventory, but remains covered by the global pool drain. The owned startup timer prevents a new index operation from being scheduled after shutdown begins.


## 9. M35-A1 worker lifecycle update — 18 December 2026

The desktop worker shutdown sub-gate has now been implemented and verified on branch head `3f4da4216786ce31afd64f0422c5888360f2f65d`.

- The delayed bundled-library indexing trigger is a MainWindow-owned QTimer and is stopped on shutdown.
- All MainWindow-owned CancellableRenderWorkers are enumerated, cancellation is requested, queued jobs are cleared, and active jobs are drained before worker references and QObject receivers are destroyed.
- Generator-preview shutdown invalidates its epoch but retains the worker/signal carrier until the shared QThreadPool drains.
- `tests/test_worker_shutdown.py` verifies timer shutdown, cancellation of each worker attribute, active phrase-worker cancellation and zero active pool workers after close.

**CI:** [PR #50325705715](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325705715) and [push #50325691797](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50325691797) both passed Windows and Linux Python 3.10/3.11/3.12/3.14; each environment reported 298 passing tests. The Windows log contains no deleted-signal QRunnable teardown warning.

The overall M35 milestone remains open for target-Windows 30/180-second M25 and M24.5/M24.6 profiling, Pyo matched-level listening, and M27–M34 human listening acceptance. This update closes only the worker-lifecycle recovery sub-gate.


## 10. Current-head M35-A1 / M37-A3 regression confirmation — 18 December 2026

The latest code head used for the Windows IRO availability and SHA-256 report also re-ran the full worker shutdown regression.

- Current verification head at this checkpoint: `6f014f653381fdaf01f9660f12b59509382bbd0a`.
- Push: [#50327832580](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50327832580) — success.
- PR: [#50327844149](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50327844149) — success.
- Windows and Linux Python 3.10, 3.11, 3.12 and 3.14 each reported **301 passed**.
- No Qt deleted-signal, cross-thread timer, fatal Python or segmentation-fault diagnostics appeared in the five job logs.

This reconfirms the automated M35-A1 shutdown-safety sub-gate after the M37 changes. It still does not close target-Windows 30/180-second M25/M24.5/M24.6 profiling, matched-level Pyo listening, manual desktop lifecycle acceptance or M27–M34 human listening.

The same Windows run produced the current M37 corpus artifact: 94/94 discovered audio files indexed; 206 IRO manifest records but zero WAV payloads present in the checkout; 96 missing records have expected SHA-256 values and 110 do not. No present IRO payloads existed to verify. The new M37 reporting also compares actual hashes for available payloads and fails the benchmark on a hash mismatch or hash read error. The exact counts and benchmark timings are recorded in `docs/MILESTONES.md` and the M35–M42 roadmap.


## 11. M35-A1 — resource-budget benchmark tooling verified — 18 December 2026

The target-machine M25 benchmark has been upgraded to report generation and full round-trip real-time factors and accept optional resource limits:

- `--max-rss-gb`: process peak RSS/working-set budget across the command.
- `--max-wall-seconds`: per-duration generation/export/reopen wall-time budget.
- If no budgets are given, the runner records measurements without asserting a performance pass.
- If an RSS budget is given but memory cannot be measured, the budget fails closed.
- Windows memory measurement uses PSAPI peak working-set data; Unix uses `resource.getrusage`.

The unit tests cover per-duration wall budgets, RSS over-budget, unavailable RSS measurement and measurement-only operation.

**Branch-head CI:** [push #50329101113](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50329101113) — success. Windows and Linux Python 3.10/3.11/3.12/3.14 each reported **306 passed**. Windows M25 archive/export/reopen and CLI/benchmark smoke checks also passed. Its 5-second M25 result is not a substitute for target-hardware long-run evidence.

**Still required to close M35-A1:** execute the documented 30/180-second M25 profile on the actual target Windows device with agreed limits; profile M24.5/M24.6 at long durations; capture Pyo listening notes; manually test cancellation, restart, project switch and shutdown during active work; complete the M27–M34 listening/acceptance matrix.


## 12. M35-A1 — M24.5 / M24.6 target profiling tooling verified — 18 December 2026

The resource-budget helper was extracted to `scripts/_common.py` and is shared by M25, M24.5 and M24.6.

- `scripts/benchmark_m24_5_sidechain.py` now profiles the actual offline FX routing sidechain path over multiple durations, verifies target reduction and source immutability, and records processing RTF, RSS and route diagnostics.
- `scripts/benchmark_m24_6_feedback_network.py` now profiles multiple durations, verifies finite output and the feedback stability margin, supports a configurable bounded tail, and records processing RTF, RSS and tail diagnostics.
- Both accept optional process peak-RSS and per-duration processing-wall budgets. With no limits they record measurements only; with limits they write violations to JSON and exit non-zero.

**CI:** push [#50330686614](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50330686614) and PR [#50330696854](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50330696854) both passed on `3daea8e16d0d91c9349bd930a6fc0e4ca27e0634`. Windows and Python 3.10/3.11/3.12/3.14 each report **310 passed**. The tests execute a short M24.5 sidechain route and a short M24.6 bounded feedback render; these are regression fixtures, not 30/180-second acceptance.

**Target Windows runs:**

```powershell
python scripts/benchmark_m24_5_sidechain.py --durations 30 180 --sample-rate 48000 --output output/m24-5-target-windows.json
python scripts/benchmark_m24_6_feedback_network.py --durations 30 180 --sample-rate 48000 --max-tail-seconds 6 --output output/m24-6-target-windows.json
```

Add `--max-rss-gb` and `--max-wall-seconds` only after agreeing hardware-specific budgets. The M24.6 command uses a 6-second tail cap to exercise the processor's normal bounded tail; the script's short-CI default remains 0.15 seconds.

M35-A1 remains open until the actual Windows 30/180-second reports, matched-level listening, Pyo route audition and manual worker lifecycle acceptance are recorded.


## 13. Current-head M24.5/M24.6 CLI smoke confirmation — 18 December 2026

The standard workflow now invokes the M24.5 sidechain benchmark on Linux and invokes both M24.5 and M24.6 at 48 kHz on Windows. M24.6 retains the existing `--duration` singular alias for the existing smoke invocation while also accepting `--durations` for multi-duration profiles.

- Push [#50331491336](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50331491336) — success.
- PR [#50331495968](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50331495968) — success.
- Commit: `1afc422b4c2f0adf59ba6cad4e32544f6f4e88b3`.
- Windows and Linux Python 3.10/3.11/3.12/3.14 each report **311 passed**.
- All new Linux and Windows M24.5/M24.6 benchmark steps passed.

This verifies CLI wiring and short render contracts only. Target-Windows 30/180-second processing profiles, RSS/time budgets, matched-level Pyo auditions and human listening remain open.


## 14. M37-A3 metadata-only IRO browse/import contract verified — 18 December 2026

A new Qt UI regression proves that missing IRO WAV payloads remain visible only as manifest metadata and cannot be played or routed to Generator. It checks the visible unavailable label, selected-item metadata evidence, preview clear, no Generator signal emission, and absence of a substituted file.

- Push: [#50332552603](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50332552603) — success.
- PR: [#50332565205](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50332565205) — success.
- Each of Windows and Linux Python 3.10/3.11/3.12/3.14 reports **312 passed**.

This closes the UI-regression sub-gate for metadata-only IRO discoverability. The 206 missing WAV paths remain an asset-distribution issue, not a test or playback fallback issue.


## 15. M35-A1 / M24.5 — matched-level listening artifact verified — 18 December 2026

The new `scripts/render_m24_5_listening_example.py` renders a reference mix and an actual sidechain-processed mix from the same kick/ambience source stems. It matches processed RMS to reference RMS, then applies one common safety gain to both only when needed. It writes two 24-bit PCM WAV files and a JSON report; it does not independently normalize or limit either version.

**Windows artifact:** [workflow #50334883552](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50334883552), [artifact #17243182548](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50334883552/artifacts/17243182548).

The downloaded WAVs were inspected after export: 48 kHz stereo, 2.8 seconds, 134,400 frames; dry RMS 0.0933252542, processed RMS 0.0933252556, approximately 0.00000014 dB mismatch; peaks 0.801951 and 0.784495. The route produced 11.9796 dB maximum ducking and 3.6370 dB mean reduction. Its shared safety gain remained 1.0.

**CI:** push #50334883552 and PR #50334898687 both succeeded on `bdccf611f564d711c61dfec8f363d1e163fdbffb`. All five jobs report **321 passed** (Windows + Python 3.10/3.11/3.12/3.14); Linux and Windows pair-render steps passed. The downloaded audio is reproducibly level-matched, but a human still needs to judge whether the ducking sounds right.

The next M24.5 acceptance is human listening to this pair and, preferably, a representative real project. M35-A1 remains open for target-Windows 30/180-second performance profiles, M24.6/ M25 long-run evidence, Pyo audition of M22/M26, desktop worker lifecycle acceptance and the M27–M34 listening matrix.


## 16. M35-A1 — shared M24.5/M24.6 matched-level listening contract verified — 18 December 2026

The shared `scripts/_common.py::match_rms_pair()` helper now aligns A/B material with zero padding, matches processed RMS to reference RMS, then applies one common safety gain to both. It does not independently peak-normalise or limit either version. Reports contain RMS, gain, peaks, frame count and configured ceiling.

M24.5 and M24.6 both use this helper. M24.6 preserves its bounded feedback tail and pads the dry reference to the processed duration rather than discarding the tail.

**Current Windows artifacts:**
- [M24.5 listening pair, artifact #17242728963](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50335823260/artifacts/17242728963)
- [M24.6 listening pair, artifact #17242694027](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50335823260/artifacts/17242694027)

The exported 24-bit PCM pairs were inspected: M24.5 is 2.8 seconds / 48 kHz stereo with ~0.00000014 dB RMS mismatch; M24.6 is 4.0238 seconds / 48 kHz mono, including a 1.2238-second tail, with ~0.000000013 dB RMS mismatch. Neither pair required additional common safety attenuation.

**CI:** push [#50335823260](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50335823260) and PR [#50335837599](https://github.com/ilyaminineli/eli_lab-reawarp/actions/runs/50335837599) passed on `60333bb92b1fae65a3fa191cd24425b49fc02fc7`; all five jobs reported **325 passed**. Both matched-level audio-generation steps and Windows artifact uploads passed. No Qt shutdown warnings/crash signatures were found.

This closes the reusable RMS-match/export regression sub-gate, not artistic acceptance. The next human step is to audition M24.5 and M24.6 A/B pairs, then compare representative material. M35-A1 also still requires actual target-Windows 30/180-second performance reports, matched-level Pyo audition for M22/M26, manual close/cancel/restart/project-switch checks and M27–M34 human listening.


## 17. M22/M26 — reproducible opt-in Pyo audition tool added — 18 December 2026

Added `scripts/render_m22_m26_pyo_audition.py` and `docs/M22_M26_PYO_AUDITION.md`.

This command requires the optional `.[pyo]` extra and explicitly imports Pyo and SoundFile before doing any render. It loads an exported Reawarp project, honours its saved routing and optional automation, and invokes the existing project FX-routing pipeline. It rejects projects without an active non-bypassed Pyo insert or a send feeding a wet SPACE/ECHO return; sidechain-only/NumPy-only work is not described as Pyo.

The output is an RMS-matched dry-reference/Pyo-routed master pair, dry and processed stems, Pyo return renders, exact normalized routing/automation snapshots and a report of backend versions, active paths, route/meter/tail data and level match. Original project buffers/files are not modified.

The portable contract tests monkeypatch the Pyo entry point with a deterministic stand-in to verify route invocation, source immutability, active-path detection, matched bundle and no-active-Pyo refusal. They do **not** verify the Pyo backend's rendered audio.

**CI:** push #50338144876 and PR #50338152559 passed on `d8340b9397071edc02c9271c5caa0c0fb1a7f556`; Windows and Python 3.10/3.11/3.12/3.14 each report **328 passed**. Default CI does not install `.[pyo]`.

**Still open:** run the audition on the actual Windows/Pyo environment with a representative project, then listen and record human acceptance. M22/M26 remain Pyo/human-listening open; this tool is preparation for that evidence, not the evidence itself. M35-A1 also remains open for target-Windows 30/180-second M24.5/M24.6/M25 profiles and desktop lifecycle checks.
