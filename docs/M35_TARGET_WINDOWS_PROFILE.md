# M35 target-Windows long-run profile

This wrapper runs the three existing benchmarks sequentially with the same durations and sample rate:

- M25 generation → project export → reopen;
- M24.5 offline sidechain routing;
- M24.6 bounded feedback network.

Each child process writes its own detailed JSON report, including its own peak RSS measurement and per-duration processing/round-trip times. The wrapper writes an aggregate report and fails if any child exits non-zero or reports a failed budget. Peak RSS is per child process, not a combined memory high-water mark.

## Run on the target Windows machine

From the repository root:

```powershell
python scripts/profile_m35_target_windows.py --require-windows --durations 30 180 --sample-rate 48000 --m24-6-max-tail-seconds 1.8 --output output/m35-target-windows
```

The output directory will contain:

- `m25-project-archive.json`
- `m24-5-sidechain.json`
- `m24-6-feedback-network.json`
- `m35-target-windows-profile.json`

No performance threshold is assumed by default. After agreeing machine-specific limits, add `--max-rss-gb` and `--max-wall-seconds`; both are passed to all three child benchmarks. The wall-time limit is applied independently to every requested duration (M25 round-trip for M25; DSP processing time for M24.5/M24.6). A requested RSS budget fails closed if the host cannot measure it.

Example with illustrative—not preset—limits:

```powershell
python scripts/profile_m35_target_windows.py --require-windows --durations 30 180 --sample-rate 48000 --max-rss-gb 4 --max-wall-seconds 240 --output output/m35-target-windows
```

The aggregate JSON records the exact commands, child exit statuses, stdout/stderr, environment and all child reports. Keep the complete output folder as the M35-A1/M14 acceptance artifact.
