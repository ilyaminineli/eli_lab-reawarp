# M22 / M26 optional Pyo audition

This is a manual, opt-in listening path for an exported Reawarp project. It uses the actual offline Pyo backend; it is deliberately not part of the portable NumPy CI matrix.

## Prepare

1. Install the optional dependency group in the environment used to run Reawarp:

   ```powershell
   python -m pip install -e ".[pyo]"
   ```

2. Export the project as a normal Reawarp project folder with source stems and its saved `fx_routing.json` / optional `fx_automation.json`. The audition runner reads the existing project snapshot; it does not modify or save changes back to that project.
3. Confirm that at least one non-bypassed per-stem insert or one send feeding a wet SPACE/ECHO return is enabled. A sidechain-only route does not invoke Pyo and is rejected by this audition command.

## Render

From the repository root:

   ```powershell
   python scripts/render_m22_m26_pyo_audition.py --project "D:\\Reawarp\\Exports\\MyProject" --output "D:\\Reawarp\\Auditions\\MyProject-Pyo"
   ```

The command preflights both `pyo` and `soundfile`, loads the project, renders the saved routing through `render_fx_routing()`, and exits with a clear error if Pyo cannot be imported or no Pyo path is active.

It writes:

- `master_dry_reference.wav` — the same project with inserts, sends, returns and sidechains bypassed while retaining project fader/pan/mute/solo settings;
- `master_pyo_rms_matched.wav` — actual Pyo-routed master, RMS-matched to the dry reference with one common peak-safety gain;
- `stems_dry/` and `stems_pyo/` — corresponding per-stem renders;
- `returns_pyo/` — SPACE/ECHO wet return renders;
- `fx_routing_used.json` and, when present, `fx_automation_used.json` — exact normalized settings used for the render;
- `m22_m26_pyo_audition_report.json` — Pyo/SoundFile versions, routing source, actual active Pyo paths, render metadata, snapshot filenames and match measurements.

The project source stems and project files are not modified. The report records whether the configured RMS target was reached under the safety ceiling; a low-headroom mix may be capped by the ceiling rather than forced louder.

## Acceptance notes

Listen to the dry/Pyo master pair at matched level first, then use the stem and return files to locate what changed. Record project name/fingerprint, Pyo and SoundFile versions, Windows/audio-device context, route preset/insert/sends/returns, perceived difference, artifacts, and a human keep/revise/reject decision. Do not mark M22 or M26 accepted solely because a render completed: the CI test uses a deterministic stand-in to exercise route/report contracts and does not test Pyo sound.
