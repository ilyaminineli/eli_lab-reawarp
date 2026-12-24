"""Local provenance-aware import for externally generated OpenAI Sound assets.

OpenAI Sound has no public API integration here. This module only indexes an
audio file the creator has already downloaded and explicitly selected.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterable

from reawarp.library.acquisition import import_material_asset
from reawarp.library.store import LibraryAsset, SampleLibrary

_SCHEMA_VERSION = 1
_PROVIDER = "openai_sound"
_SURFACES = {"chatgpt_work", "codex"}


def import_openai_sound_asset(
    library: SampleLibrary,
    path: str | Path,
    *,
    prompt: str | None = None,
    generation_surface: str | None = None,
    generated_at: str | None = None,
    role: str | None = None,
    tags: Iterable[str] = (),
) -> LibraryAsset:
    """Index an already-generated file and attach creator-supplied provenance.

    The audio file is never rewritten. Unknown generation details are omitted;
    no model version, hidden settings, rights status, or timestamp is inferred.
    """
    if not isinstance(library, SampleLibrary):
        raise TypeError("library must be a SampleLibrary")

    if prompt is not None and not isinstance(prompt, str):
        raise TypeError("prompt must be a string or None")
    if generation_surface is not None:
        surface = str(generation_surface).strip().casefold()
        if surface not in _SURFACES:
            raise ValueError(
                "generation_surface must be 'chatgpt_work', 'codex', or None"
            )
    else:
        surface = None

    if generated_at is not None:
        if not isinstance(generated_at, str):
            raise TypeError("generated_at must be an ISO-8601 string or None")
        try:
            datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("generated_at must be a valid ISO-8601 timestamp") from exc

    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)

    provenance: dict[str, object] = {
        "schema_version": _SCHEMA_VERSION,
        "provider": _PROVIDER,
    }
    if prompt is not None:
        provenance["prompt"] = prompt
    if surface is not None:
        provenance["generation_surface"] = surface
    if generated_at is not None:
        provenance["generated_at"] = generated_at

    normalized_tags = tuple(tags) + ("openai-sound", "external-generation")
    details = {
        key: value
        for key, value in provenance.items()
        if key != "schema_version"
    }
    return import_material_asset(
        library,
        source,
        origin="external_generation",
        details=details,
        role=role,
        tags=normalized_tags,
        metadata={"external_generation": provenance},
    )
