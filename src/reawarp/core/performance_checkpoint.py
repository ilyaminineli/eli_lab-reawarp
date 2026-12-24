"""Crash-safe persistence for autonomous performance session checkpoints.

A checkpoint is an immutable directory containing a complete Reawarp project,
versioned session state and full decision record. A small atomic pointer selects
the latest complete checkpoint; incomplete staging directories are never used
for resume.
"""

from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Mapping

from reawarp.composition.performance import (
    PerformanceRecord,
    PerformanceState,
)
from reawarp.core.project import ReawarpProject
from reawarp.variations import clone_project, project_fingerprint

CHECKPOINT_FORMAT = "eli_lab_reawarp_performance_checkpoint"
CHECKPOINT_SCHEMA_VERSION = 1
_POINTER_FORMAT = "eli_lab_reawarp_performance_checkpoint_pointer"
_CHECKPOINT_ID = re.compile(
    r"^revision-[0-9]{8}-[0-9a-f]{12,16}-[0-9]{6}(?:-[0-9a-f]{12})?$")


def _cancelled(cancel_event: Any | None, operation: str) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise RuntimeError(f"performance checkpoint {operation} cancelled")


def _canonical_json(value: Mapping[str, Any]) -> bytes:
    return json.dumps(
        dict(value),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _digest(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(_canonical_json(value)).hexdigest()


def _write_json(path: Path, value: Mapping[str, Any]) -> None:
    data = json.dumps(
        dict(value),
        sort_keys=True,
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    ) + "\n"
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


class PerformanceCheckpointStore:
    """Save/load immutable, integrity-checked performance checkpoints."""

    _MINIMUM_FREE_RESERVE = 16 * 1024 * 1024

    @staticmethod
    def _published_checkpoint_id(root: Path) -> str | None:
        pointer_path = root / "latest.json"
        if not pointer_path.is_file():
            return None
        try:
            pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
            checkpoint_id = str(pointer.get("checkpoint_id", ""))
        except (OSError, ValueError, TypeError, AttributeError):
            return None
        if (
            _CHECKPOINT_ID.fullmatch(checkpoint_id)
            and (root / "checkpoints" / checkpoint_id).is_dir()
        ):
            return checkpoint_id
        return None

    @staticmethod
    def _prune_checkpoints(
        checkpoint_root: Path,
        *,
        keep: set[str],
    ) -> None:
        """Remove obsolete full-project snapshots without touching the published one."""
        try:
            entries = tuple(checkpoint_root.iterdir())
        except OSError:
            return
        for entry in entries:
            if not entry.is_dir():
                continue
            if entry.name.startswith(".checkpoint-staging-"):
                # Staging directories are never valid recovery points. Remove
                # leftovers from an unclean process exit before checking space.
                shutil.rmtree(entry, ignore_errors=True)
            elif (
                _CHECKPOINT_ID.fullmatch(entry.name)
                and entry.name not in keep
            ):
                # A failed cleanup must not invalidate a newly published checkpoint.
                shutil.rmtree(entry, ignore_errors=True)

    @staticmethod
    def _estimated_export_bytes(project: ReawarpProject) -> int:
        """Estimate WAV and copied sample-asset bytes, excluding derived masters."""
        from reawarp.core.manifest import _resolve_source_path

        total = 0
        projects = [project, *project.variation_candidates.values()]
        for candidate in projects:
            for audio in candidate.stems.values():
                shape = getattr(audio, "shape", ())
                if len(shape) == 1:
                    frames, channels = int(shape[0]), 2
                elif len(shape) == 2:
                    frames, channels = int(shape[0]), int(shape[1])
                else:
                    continue
                if frames > 0 and channels in (1, 2):
                    total += frames * channels * 3 + 44

            config = candidate.config.to_dict()
            asset_paths: set[str] = set()
            sample_paths = config.get("sample_paths", {})
            if isinstance(sample_paths, dict):
                asset_paths.update(str(value) for value in sample_paths.values())
            sample_banks = config.get("sample_banks", {})
            if isinstance(sample_banks, dict):
                for entries in sample_banks.values():
                    if isinstance(entries, list):
                        asset_paths.update(
                            str(entry["path"])
                            for entry in entries
                            if isinstance(entry, dict) and entry.get("path")
                        )
            for configured_path in asset_paths:
                try:
                    source = _resolve_source_path(configured_path)
                    if source.is_file():
                        total += int(source.stat().st_size)
                except (OSError, RuntimeError, ValueError):
                    continue
        return total

    @staticmethod
    def _format_bytes(value: int) -> str:
        amount = float(value)
        for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
            if amount < 1024.0 or unit == "TiB":
                return f"{amount:.1f} {unit}"
            amount /= 1024.0
        return f"{amount:.1f} TiB"

    def save(
        self,
        project: ReawarpProject,
        state: PerformanceState,
        record: PerformanceRecord,
        path: str | Path,
        *,
        cancel_event: Any | None = None,
    ) -> Path:
        """Publish one complete checkpoint and atomically update latest.json."""
        if not isinstance(project, ReawarpProject):
            raise TypeError("checkpoint project must be a ReawarpProject")
        if not isinstance(state, PerformanceState):
            raise TypeError("checkpoint state must be a PerformanceState")
        if not isinstance(record, PerformanceRecord):
            raise TypeError("checkpoint record must be a PerformanceRecord")
        if state.performance_id != record.performance_id:
            raise ValueError(
                "checkpoint state and record performance IDs differ")
        if record.state != state:
            raise ValueError(
                "checkpoint record must contain the exact saved state")

        _cancelled(cancel_event, "save")
        fingerprint = project_fingerprint(project)
        if state.project_fingerprint is not None and (
            state.project_fingerprint != fingerprint
        ):
            raise ValueError(
                "checkpoint state project fingerprint does not match project")
        if record.output_project_fingerprint is not None and (
            record.output_project_fingerprint != fingerprint
        ):
            raise ValueError(
                "checkpoint record project fingerprint does not match project")
        if record.source_project_fingerprint != state.source_project_fingerprint:
            raise ValueError(
                "checkpoint source project fingerprint does not match state")

        state_record = state.to_dict()
        performance_record = record.to_dict()
        payload = {
            "format": CHECKPOINT_FORMAT,
            "schema_version": CHECKPOINT_SCHEMA_VERSION,
            "performance_id": state.performance_id,
            "revision": state.revision,
            "decision_index": state.decision_index,
            "project_fingerprint": fingerprint,
            "state": state_record,
            "record": performance_record,
        }
        checkpoint_hash = _digest(payload)
        # Include the payload digest so a terminal/checkpointed state at
        # the same project revision can supersede its earlier checkpoint.
        checkpoint_id = (
            f"revision-{state.revision:08d}-{fingerprint[:12]}-"
            f"{state.decision_index:06d}-{checkpoint_hash[:12]}"
        )

        root = Path(path).expanduser().resolve()
        checkpoint_root = root / "checkpoints"
        checkpoint_root.mkdir(parents=True, exist_ok=True)
        destination = checkpoint_root / checkpoint_id

        # A checkpoint is a complete snapshot and contains the full decision
        # history. Older snapshots are redundant; keep the published one until
        # its replacement is complete, then retain only the new snapshot.
        published_id = self._published_checkpoint_id(root)
        protected_ids = {checkpoint_id}
        if published_id is not None:
            protected_ids.add(published_id)
            self._prune_checkpoints(
                checkpoint_root, keep=protected_ids
            )
        else:
            # Even when no pointer exists, abandoned staging folders are not
            # valid checkpoints and can otherwise strand a large amount of disk.
            retained_ids = {
                entry.name for entry in checkpoint_root.iterdir()
                if entry.is_dir() and _CHECKPOINT_ID.fullmatch(entry.name)
            }
            self._prune_checkpoints(
                checkpoint_root, keep=retained_ids
            )

        if destination.exists():
            # Idempotent retries after a crash between directory publish and
            # pointer update must reuse the same complete checkpoint.
            existing_project, existing_state, existing_record = self._load_directory(
                destination,
                expected_checkpoint_hash=checkpoint_hash,
                cancel_event=cancel_event,
            )
            if (
                existing_state != state
                or existing_record != record
                or project_fingerprint(existing_project) != fingerprint
            ):
                raise ValueError(
                    "checkpoint revision already exists with different contents"
                )
            self._publish_pointer(
                root,
                checkpoint_id,
                checkpoint_hash,
                cancel_event=cancel_event,
            )
            self._prune_checkpoints(
                checkpoint_root, keep={checkpoint_id}
            )
            return destination

        estimated_bytes = self._estimated_export_bytes(project)
        reserve_bytes = max(
            self._MINIMUM_FREE_RESERVE,
            int(estimated_bytes * 0.05),
        )
        required_bytes = estimated_bytes + reserve_bytes
        free_bytes = shutil.disk_usage(checkpoint_root).free
        if free_bytes < required_bytes:
            message = (
                "insufficient free space for a performance checkpoint at "
                f"{root}: approximately {self._format_bytes(required_bytes)} "
                "is required (including a safety reserve), but only "
                f"{self._format_bytes(free_bytes)} is free. Choose a checkpoint "
                "folder on another drive or free disk space; the last complete "
                "checkpoint has been preserved."
            )
            raise OSError(errno.ENOSPC, message, str(root))

        staging = Path(
            tempfile.mkdtemp(prefix=".checkpoint-staging-",
                             dir=checkpoint_root)
        )
        try:
            _cancelled(cancel_event, "save")
            archived_project = clone_project(project)
            metadata = dict(archived_project.metadata)
            metadata["performance"] = performance_record
            archived_project.metadata = metadata
            archived_project.export(
                staging / "project",
                include_master=False,
                asset_policy="copy",
                cancel_event=cancel_event,
            )
            _cancelled(cancel_event, "save")
            _write_json(
                staging / "checkpoint.json",
                {**payload, "integrity_sha256": checkpoint_hash},
            )
            _cancelled(cancel_event, "save")
            # Both paths are on the same volume. The immutable directory is
            # visible only after its project, state and record are complete.
            os.replace(staging, destination)
            staging = None
            _cancelled(cancel_event, "publish")
            self._publish_pointer(
                root,
                checkpoint_id,
                checkpoint_hash,
                cancel_event=cancel_event,
            )
            self._prune_checkpoints(
                checkpoint_root, keep={checkpoint_id}
            )
            return destination
        finally:
            if staging is not None and staging.exists():
                shutil.rmtree(staging, ignore_errors=True)

    def _publish_pointer(
        self,
        root: Path,
        checkpoint_id: str,
        checkpoint_hash: str,
        *,
        cancel_event: Any | None = None,
    ) -> None:
        _cancelled(cancel_event, "pointer update")
        if not _CHECKPOINT_ID.fullmatch(checkpoint_id):
            raise ValueError("invalid performance checkpoint ID")
        pointer = {
            "format": _POINTER_FORMAT,
            "schema_version": CHECKPOINT_SCHEMA_VERSION,
            "checkpoint_id": checkpoint_id,
            "checkpoint_sha256": checkpoint_hash,
        }
        temporary = root / f".latest-{checkpoint_hash[:12]}.tmp"
        latest = root / "latest.json"
        try:
            _write_json(temporary, pointer)
            _cancelled(cancel_event, "pointer update")
            os.replace(temporary, latest)
        finally:
            if temporary.exists():
                temporary.unlink()

    def load_latest(
        self,
        path: str | Path,
        *,
        cancel_event: Any | None = None,
    ) -> tuple[ReawarpProject, PerformanceState, PerformanceRecord]:
        """Load the checkpoint named by the atomically published latest pointer."""
        root = Path(path).expanduser().resolve()
        pointer_path = root / "latest.json"
        if not pointer_path.is_file():
            raise FileNotFoundError(
                f"performance checkpoint pointer not found: {pointer_path}"
            )
        _cancelled(cancel_event, "load")
        pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
        if (
            not isinstance(pointer, dict)
            or pointer.get("format") != _POINTER_FORMAT
            or pointer.get("schema_version") != CHECKPOINT_SCHEMA_VERSION
        ):
            raise ValueError(
                "unsupported or invalid performance checkpoint pointer")
        checkpoint_id = str(pointer.get("checkpoint_id", ""))
        if not _CHECKPOINT_ID.fullmatch(checkpoint_id):
            raise ValueError("invalid performance checkpoint ID in pointer")
        return self._load_directory(
            root / "checkpoints" / checkpoint_id,
            expected_checkpoint_hash=str(pointer.get("checkpoint_sha256", "")),
            cancel_event=cancel_event,
        )

    def load(
        self,
        path: str | Path,
        *,
        cancel_event: Any | None = None,
    ) -> tuple[ReawarpProject, PerformanceState, PerformanceRecord]:
        """Load an explicit checkpoint directory or the latest checkpoint in a root."""
        selected = Path(path).expanduser().resolve()
        if (selected / "latest.json").is_file():
            return self.load_latest(selected, cancel_event=cancel_event)
        if (selected / "checkpoint.json").is_file():
            return self._load_directory(selected, cancel_event=cancel_event)
        raise FileNotFoundError(
            f"no performance checkpoint or latest pointer found at {selected}"
        )

    def _load_directory(
        self,
        directory: Path,
        *,
        expected_checkpoint_hash: str | None = None,
        cancel_event: Any | None = None,
    ) -> tuple[ReawarpProject, PerformanceState, PerformanceRecord]:
        _cancelled(cancel_event, "load")
        checkpoint_path = (directory / "checkpoint.json").resolve()
        if not checkpoint_path.is_file():
            raise FileNotFoundError(
                f"performance checkpoint data is missing: {checkpoint_path}"
            )
        data = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        if (
            not isinstance(data, dict)
            or data.get("format") != CHECKPOINT_FORMAT
            or data.get("schema_version") != CHECKPOINT_SCHEMA_VERSION
        ):
            raise ValueError(
                "unsupported or invalid performance checkpoint schema")
        integrity = str(data.get("integrity_sha256", ""))
        payload = {key: value for key, value in data.items() if key !=
                   "integrity_sha256"}
        if not integrity or _digest(payload) != integrity:
            raise ValueError(
                "performance checkpoint integrity verification failed")
        if expected_checkpoint_hash is not None and (
            expected_checkpoint_hash != integrity
        ):
            raise ValueError(
                "performance checkpoint integrity does not match latest pointer")

        state = PerformanceState.from_dict(data["state"])
        record = PerformanceRecord.from_dict(data["record"])
        if (
            state.performance_id != data.get("performance_id")
            or record.performance_id != state.performance_id
            or record.state != state
            or state.revision != data.get("revision")
            or state.decision_index != data.get("decision_index")
        ):
            raise ValueError(
                "performance checkpoint state and record are inconsistent")
        project_path = (directory / "project").resolve()
        if project_path.parent != directory.resolve() or not project_path.is_dir():
            raise ValueError(
                "performance checkpoint project path is missing or unsafe")
        project = ReawarpProject.load(project_path, cancel_event=cancel_event)
        actual_fingerprint = project_fingerprint(project)
        expected_fingerprint = str(data.get("project_fingerprint", ""))
        if actual_fingerprint != expected_fingerprint:
            raise ValueError(
                "performance checkpoint project fingerprint mismatch")
        if state.project_fingerprint is not None and (
            actual_fingerprint != state.project_fingerprint
        ):
            raise ValueError(
                "performance checkpoint state project fingerprint mismatch")
        if record.output_project_fingerprint is not None and (
            actual_fingerprint != record.output_project_fingerprint
        ):
            raise ValueError(
                "performance checkpoint record project fingerprint mismatch")
        embedded = project.metadata.get("performance")
        if embedded != record.to_dict():
            raise ValueError(
                "performance checkpoint project record does not match sidecar")
        return project, state, record
