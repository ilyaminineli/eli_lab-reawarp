"""Install optional local IRO WAV payloads without downloading or overwriting data.

The repository tracks IRO manifests and metadata separately from some generated WAV
payloads. This tool stages a local payload directory into samples/Iro while
preserving manifest-relative paths and verifying expected SHA-256 values where the
manifest provides them. It never fetches remote assets or substitutes missing audio.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

from reawarp.samples.iro import IRO_ROOT, IROAsset, load_iro_assets

PACK_LAYOUTS = {
    "experimental-drum-kit-211": "experimental-drum-kit-211",
    "sound-fx-211": "sound-fx-211",
    "sound-lab-211": "sound-lab-211",
    "entities": "",
}
VALID_SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")
ERROR_STATUSES = {
    "missing_source",
    "unsafe_source_path",
    "unsafe_destination_path",
    "invalid_manifest_hash",
    "manifest_hash_mismatch",
    "destination_conflict",
    "copy_error",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _contained_path(root: Path, relative_path: str) -> Path:
    """Resolve a manifest path and reject absolute/traversal/symlink escapes."""
    value = str(relative_path).replace("\\", "/")
    parsed = PurePosixPath(value)
    if parsed.is_absolute() or not parsed.parts or any(
        part in {"", ".", ".."} for part in parsed.parts
    ):
        raise ValueError(f"unsafe relative path: {relative_path}")
    candidate = (root / Path(*parsed.parts)).resolve()
    resolved_root = root.resolve()
    if candidate == resolved_root or resolved_root not in candidate.parents:
        raise ValueError(f"path escapes asset root: {relative_path}")
    if candidate.suffix.lower() != ".wav":
        raise ValueError(f"IRO payload is not a WAV file: {relative_path}")
    return candidate


def _pack_relative_root(pack: str) -> str:
    try:
        return PACK_LAYOUTS[pack]
    except KeyError as exc:
        raise ValueError(f"unsupported IRO pack: {pack}") from exc


def _paths_for_asset(
    asset: IROAsset,
    source_root: Path,
    destination_root: Path,
) -> tuple[Path, Path]:
    pack_root = _pack_relative_root(asset.pack)
    relative = asset.relative_path
    source_base = source_root / pack_root if pack_root else source_root
    destination_base = destination_root / pack_root if pack_root else destination_root
    return (
        _contained_path(source_base, relative),
        _contained_path(destination_base, relative),
    )


def _copy_exclusive(source: Path, destination: Path, expected_copy_sha256: str) -> None:
    """Copy to a previously absent path, checking bytes and never overwriting."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    descriptor = os.open(destination, flags, 0o644)
    try:
        with os.fdopen(descriptor, "wb") as output, source.open("rb") as input_stream:
            digest = hashlib.sha256()
            for block in iter(lambda: input_stream.read(1024 * 1024), b""):
                output.write(block)
                digest.update(block)
            output.flush()
            os.fsync(output.fileno())
        if digest.hexdigest() != expected_copy_sha256:
            raise OSError("copied bytes differ from the source payload")
    except Exception:
        try:
            destination.unlink(missing_ok=True)
        finally:
            raise


def install_iro_assets(
    assets: Iterable[IROAsset],
    *,
    source_root: Path,
    destination_root: Path = IRO_ROOT,
    apply: bool = False,
) -> dict[str, Any]:
    """Plan or install manifest-referenced files from a local IRO payload root."""
    source_root = Path(source_root).expanduser().resolve()
    destination_root = Path(destination_root).expanduser().resolve()
    items: list[dict[str, Any]] = []

    for asset in assets:
        item: dict[str, Any] = {
            "asset_id": asset.asset_id,
            "pack": asset.pack,
            "relative_path": asset.relative_path,
            "expected_sha256": asset.sha256 or None,
            "status": "pending",
        }
        try:
            source, destination = _paths_for_asset(
                asset, source_root, destination_root
            )
        except ValueError as exc:
            item.update(status="unsafe_source_path", reason=str(exc))
            items.append(item)
            continue

        expected = (asset.sha256 or "").strip().lower()
        if expected and not VALID_SHA256.fullmatch(expected):
            item.update(
                status="invalid_manifest_hash",
                reason="manifest SHA-256 is not 64 hexadecimal characters",
            )
            items.append(item)
            continue

        if not source.is_file():
            item.update(status="missing_source", source_path=str(source))
            items.append(item)
            continue

        try:
            source_digest = sha256_file(source)
        except OSError as exc:
            item.update(status="copy_error", reason=f"cannot hash source: {exc}")
            items.append(item)
            continue

        item["source_sha256"] = source_digest
        if expected and source_digest != expected:
            item.update(
                status="manifest_hash_mismatch",
                reason="local source SHA-256 does not match the repository manifest",
            )
            items.append(item)
            continue

        try:
            # Resolve/check the destination separately to prevent a symlink escape.
            pack_root = _pack_relative_root(asset.pack)
            destination_base = destination_root / pack_root if pack_root else destination_root
            destination = _contained_path(destination_base, asset.relative_path)
        except ValueError as exc:
            item.update(status="unsafe_destination_path", reason=str(exc))
            items.append(item)
            continue

        if destination.exists():
            try:
                destination_digest = sha256_file(destination)
            except OSError as exc:
                item.update(
                    status="destination_conflict",
                    destination_path=str(destination),
                    reason=f"existing destination cannot be read: {exc}",
                )
                items.append(item)
                continue
            item["destination_sha256"] = destination_digest
            if destination_digest == source_digest:
                item.update(
                    status=(
                        "already_present_verified"
                        if expected
                        else "already_present_unverified"
                    ),
                    destination_path=str(destination),
                    manifest_verified=bool(expected),
                )
            else:
                item.update(
                    status="destination_conflict",
                    destination_path=str(destination),
                    reason="destination exists with different content; refusing overwrite",
                )
            items.append(item)
            continue

        item["destination_path"] = str(destination)
        item["manifest_verified"] = bool(expected)
        if not apply:
            item["status"] = "planned_verified" if expected else "planned_unverified"
            items.append(item)
            continue

        try:
            _copy_exclusive(source, destination, source_digest)
        except FileExistsError:
            # Another process may have created the path after the existence check.
            try:
                destination_digest = sha256_file(destination)
            except OSError:
                destination_digest = ""
            if destination_digest == source_digest:
                item["status"] = (
                    "already_present_verified" if expected else "already_present_unverified"
                )
            else:
                item.update(
                    status="destination_conflict",
                    reason="destination appeared during install; refusing overwrite",
                )
        except OSError as exc:
            item.update(status="copy_error", reason=str(exc))
        else:
            item["status"] = "installed_verified" if expected else "installed_unverified"
        items.append(item)

    counts = Counter(item["status"] for item in items)
    return {
        "schema_version": 1,
        "source_root": str(source_root),
        "destination_root": str(destination_root),
        "mode": "install" if apply else "dry_run",
        "total_assets": len(items),
        "summary": dict(sorted(counts.items())),
        "error_count": sum(counts.get(status, 0) for status in ERROR_STATUSES),
        "items": items,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-root",
        required=True,
        type=Path,
        help="local directory containing the four IRO pack folders",
    )
    parser.add_argument(
        "--destination-root",
        type=Path,
        default=IRO_ROOT,
        help=f"IRO install root (default: {IRO_ROOT})",
    )
    parser.add_argument(
        "--pack",
        action="append",
        choices=sorted(PACK_LAYOUTS),
        help="install only this pack; may be supplied more than once",
    )
    parser.add_argument(
        "--install",
        action="store_true",
        help="copy files; without this flag the command only reports a dry-run",
    )
    parser.add_argument("--report", type=Path, help="write the JSON report to this path")
    args = parser.parse_args()

    if not args.source_root.is_dir():
        parser.error(f"--source-root is not a directory: {args.source_root}")

    assets = load_iro_assets()
    if args.pack:
        selected = set(args.pack)
        assets = [asset for asset in assets if asset.pack in selected]

    report = install_iro_assets(
        assets,
        source_root=args.source_root,
        destination_root=args.destination_root,
        apply=args.install,
    )
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(encoded + "\n", encoding="utf-8")
    print(
        f"IRO {report['mode']}: {report['total_assets']} manifest records · "
        f"{report['summary']} · {report['error_count']} error(s)"
    )
    if not args.install:
        print("DRY RUN ONLY: no files were copied. Pass --install to copy validated assets.")
    if report["error_count"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
