"""Generic, provenance-aware ingestion for the local sound material archive."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from reawarp.library.store import LibraryAsset, SampleLibrary

_SCHEMA_VERSION = 1
_ORIGINS = {
    "field_recording",
    "found_audio",
    "internal_synthesis",
    "external_generation",
    "other",
}


def import_material_asset(
    library: SampleLibrary,
    path: str | Path,
    *,
    origin: str,
    details: dict[str, Any] | None = None,
    source_reference: str | None = None,
    role: str | None = None,
    tags: Iterable[str] = (),
    metadata: dict[str, Any] | None = None,
) -> LibraryAsset:
    """Index a local audio file and record creator-supplied acquisition context.

    Origin is deliberately a small, explicit vocabulary. Details are descriptive
    provenance, not machine-inferred meaning. The original audio is never changed.
    """
    if not isinstance(library, SampleLibrary):
        raise TypeError("library must be a SampleLibrary")

    normalized_origin = str(origin).strip().casefold()
    if normalized_origin not in _ORIGINS:
        raise ValueError(f"origin must be one of: {', '.join(sorted(_ORIGINS))}")

    if details is not None and not isinstance(details, dict):
        raise TypeError("details must be a dictionary or None")
    if source_reference is not None:
        if not isinstance(source_reference, str):
            raise TypeError("source_reference must be a string or None")
        source_reference = source_reference.strip()
        if not source_reference:
            raise ValueError("source_reference must not be empty")

    if metadata is not None and not isinstance(metadata, dict):
        raise TypeError("metadata must be a dictionary or None")
    extra = dict(metadata or {})
    if "material_origin" in extra:
        raise ValueError("metadata must not override material_origin")
    provenance: dict[str, Any] = {
        "schema_version": _SCHEMA_VERSION,
        "origin": normalized_origin,
    }
    if source_reference is not None:
        provenance["source_reference"] = source_reference
    if details:
        provenance["details"] = details
    extra["material_origin"] = provenance

    try:
        json.dumps(extra, ensure_ascii=False, sort_keys=True, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("material metadata must contain finite JSON-compatible data") from exc

    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if isinstance(tags, str):
        raise TypeError("tags must be an iterable of tag strings, not a string")

    normalized_tags = tuple(tags) + (
        "material-origin",
        f"origin:{normalized_origin}",
    )
    return library.index_file(
        source,
        asset_type="sample",
        role=role,
        tags=normalized_tags,
        metadata=extra,
    )
