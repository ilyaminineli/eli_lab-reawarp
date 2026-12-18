# IRO local payload distribution

**Scope:** optional, local-only WAV payload installation for the manifest-backed IRO packs.

Reawarp tracks the IRO pack manifests and metadata, but the corresponding WAV payloads are not all present in a clean repository checkout. The repository-wide `*.wav` ignore rule is retained: installing large sample libraries must not silently alter the repository or upload private/local material.

All IRO loaders use the same root. By default it is the checkout's `samples/Iro` directory. To keep large assets outside the Git checkout, set `REAWARP_IRO_ROOT` to a dedicated local folder before launching both the installer and Reawarp:

```powershell
$env:REAWARP_IRO_ROOT = "D:\Reawarp-IRO"
```

This setting is read by the IRO module when the process starts. Use the same environment setting for indexing, verification and the desktop application.

The installer copies from a user-supplied local directory. It does not download assets, fetch an external URL, generate substitute audio, rewrite manifests, or overwrite an existing WAV.

## Expected source layout

The `--source-root` directory must contain the four pack roots, with the files arranged exactly as their manifests specify:

```text
IRO-Payloads/
├── experimental-drum-kit-211/
│   └── <manifest-relative WAV paths>
├── sound-fx-211/
│   └── <manifest-relative WAV paths>
├── sound-lab-211/
│   └── <manifest-relative WAV paths>
└── entities/
    └── <manifest-relative WAV paths>
```

For the entity pack, the manifest paths are rooted at the IRO root (for example, `entities/boundary_shard/...`). The other three packs use paths relative to their own pack directory. The installer preserves this distinction.

## Workflow

First inspect a plan without copying any files:

```powershell
python scripts/install_iro_assets.py --source-root "D:\IRO-Payloads" --report output/iro-install-plan.json
```

Install only after inspecting the report:

```powershell
python scripts/install_iro_assets.py --source-root "D:\IRO-Payloads" --install --report output/iro-install-report.json
```

A single pack can be selected by repeating `--pack`:

```powershell
python scripts/install_iro_assets.py --source-root "D:\IRO-Payloads" --pack experimental-drum-kit-211 --install --report output/iro-drum-install.json
```

Other pack names are `sound-fx-211`, `sound-lab-211` and `entities`. The destination is the active `IRO_ROOT`: the repository's `samples/Iro` directory by default, or the folder configured through `REAWARP_IRO_ROOT`.

## Integrity and overwrite rules

- If the manifest provides SHA-256, the source WAV must match it before installation. A mismatch is rejected and never copied.
- If the manifest has no expected SHA-256, the file may be copied only as **unverified**. The report includes a computed source hash to check that the copy itself preserved the bytes, but that computed hash is not proof of provenance or authenticity.
- An existing destination with identical bytes is reported as already present. An existing destination with different bytes is a conflict; the installer never overwrites it.
- Missing source files remain missing and are reported. No other sample is substituted.
- Absolute paths, traversal paths and symlinks escaping the selected source/destination roots are rejected.
- A dry-run is the default. Files are copied only when `--install` is explicitly supplied.

The JSON report records each asset's manifest hash, computed source hash, destination, status and reason, plus summary counts. A non-zero exit code indicates missing, unsafe, mismatched, conflicting or failed items. No network access is performed.

## Verification after installation

Check the full manifest integrity report:

```powershell
python -c "from reawarp.samples.iro import verify_iro_assets; import json; print(json.dumps(verify_iro_assets(), ensure_ascii=False, indent=2))"
```

Then run the corpus benchmark to confirm the available playable WAVs enter the descriptor index:

```powershell
python scripts/benchmark_library_m37.py --output output/reawarp-m37-library.json
```

Manifest discoverability and descriptor indexing are separate: a metadata-only IRO entry can still appear in the IRO manifest browser, but it cannot be previewed, imported into Generator, or returned by descriptor-based Library search until its WAV payload is present and indexed.

## Current limitation

The last inspected Windows corpus report found 206 IRO manifest records and no corresponding WAV payloads in the checkout: 96 records declare expected SHA-256 and 110 do not. This documents what the checkout contained at that point; it does not imply those files are absent from a separate local pack. Re-run the installer dry-run against the actual source directory to determine what is available locally.
