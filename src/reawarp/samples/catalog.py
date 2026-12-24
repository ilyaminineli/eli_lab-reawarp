"""Discoverable sample material bundled with the Reawarp repository.

This is a lightweight file catalogue for the Generator. The SQLite SampleLibrary
remains the richer searchable/indexed library; this module only discovers the
audio already shipped in samples/ so those sources can participate in generation
without a manual file-browser round trip.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

SUPPORTED_SAMPLE_SUFFIXES = {".wav", ".flac", ".aif", ".aiff", ".ogg"}
SAMPLE_ROOT = Path(__file__).resolve().parents[3] / "samples"

_ROLE_TOKENS = {
    # These named bass one-shots are intentional low-end source candidates.
    # Avoid a generic "bass" token so melodic bass loops are not classified
    # as kick samples by accident.
    "kick": (
        "kick",
        "bass_drum",
        "bassdrum",
        "_bd",
        "bd_",
        "808_bass",
        "synth_bass",
        "sub_bass",
        "sub_kick",
        "bass_drum",
    ),
    "snare": ("snare", "clap", "rim"),
    "hat": (
        "hihat", "hi_hat", "closed_hat", "open_hat", "hat",
        "cymbal", "ride", "crash",
    ),
}

_PREFERRED_NAMES = {
    "kick": ("kick.wav",),
    "snare": ("dwb_snare_07.wav", "ah_clap_&_snare_hit_04.wav"),
    "hat": ("evn_04_hihat_02.wav", "13_cymbal1_606.wav"),
}


@dataclass(frozen=True, slots=True)
class BundledSample:
    path: Path
    role: str
    label: str
    relative_path: str

    def __str__(self) -> str:
        return self.label


@dataclass(frozen=True, slots=True)
class BundledBreak:
    """A numbered source-break recording from the repository Breaks corpus."""

    path: Path
    family: str
    variant: int | None
    relative_path: str

    @property
    def label(self) -> str:
        number = f"{self.variant:02d}" if self.variant is not None else "—"
        return f"{self.family} / {number} · {self.path.name}"

    def catalog_metadata(self) -> dict[str, str | int | None]:
        """Return stable, JSON-safe provenance for a listening-lab manifest."""
        return {
            "collection": "samples/Breaks",
            "family": self.family,
            "variant": self.variant,
            "relative_path": self.relative_path,
        }


def classify_sample_role(path: str | Path) -> str | None:
    """Infer a coarse percussion role from a filename and its sample subfolder."""
    source = Path(path)
    parts = [part.casefold() for part in source.parts]
    if any(part == "breaks" or part.startswith("breaks") for part in parts):
        return "break"
    # IRO and user-organised packs often encode the instrument in a parent
    # directory rather than the basename. Consider the short relative path,
    # but keep the match token-based so generic "bass" folders do not become
    # kick banks accidentally.
    path_hint = "_".join(
        part.casefold().replace("-", "_").replace(" ", "_")
        for part in source.parts[-4:]
    )
    stem = source.stem.casefold().replace("-", "_").replace(" ", "_")
    name = f"{path_hint}_{stem}_{source.suffix.casefold()}"
    for role, tokens in _ROLE_TOKENS.items():
        if any(token in name for token in tokens):
            return role
    return None


def discover_bundled_samples(
    root: str | Path | None = None,
    *,
    role: str | None = None,
) -> list[BundledSample]:
    """Return bundled audio sources, optionally restricted to one drum role."""
    sample_root = Path(root).expanduser().resolve(
    ) if root is not None else SAMPLE_ROOT
    if not sample_root.is_dir():
        return []
    records: list[BundledSample] = []
    for path in sorted(sample_root.rglob("*")):
        if (
            not path.is_file()
            or path.suffix.casefold() not in SUPPORTED_SAMPLE_SUFFIXES
        ):
            continue
        detected_role = classify_sample_role(path)
        if detected_role is None or detected_role == "break":
            continue
        if role is not None and detected_role != role:
            continue
        relative = path.relative_to(sample_root).as_posix()
        records.append(
            BundledSample(
                path=path,
                role=detected_role,
                label=f"{path.name}  ·  {path.parent.name}",
                relative_path=relative,
            )
        )
    # Generated IRO drum-kit hits are indexed by their manifest instrument,
    # not necessarily by their filenames. Include them in the production role
    # banks so the repository's generated kit is available without manual
    # relinking. Keep all other IRO objects discoverable through SampleLibrary.
    try:
        from reawarp.samples.iro import load_drum_assets

        role_map = {
            "kick": "kick",
            "bass_drum": "kick",
            "sub_kick": "kick",
            "snare": "snare",
            "clap": "snare",
            "rim": "snare",
            "hat": "hat",
            "closed_hat": "hat",
            "open_hat": "hat",
            "hihat": "hat",
            "hi_hat": "hat",
            "cymbal": "hat",
            "ride": "hat",
            "crash": "hat",
        }
        seen_paths = {str(item.path.resolve()) for item in records}
        for asset in load_drum_assets():
            mapped_role = role_map.get(str(asset.role).casefold())
            if (
                not asset.available
                or mapped_role is None
                or (role is not None and mapped_role != role)
                or asset.path.suffix.casefold() not in SUPPORTED_SAMPLE_SUFFIXES
            ):
                continue
            resolved = str(asset.path.resolve())
            if resolved in seen_paths:
                continue
            seen_paths.add(resolved)
            try:
                relative = asset.path.resolve().relative_to(sample_root).as_posix()
            except ValueError:
                # A caller-supplied sample root must not leak in IRO sources
                # from the repository's default corpus.
                continue
            family = str(asset.family or asset.role)
            articulation = str(asset.articulation or "")
            detail = " / ".join(value for value in (family,
                                articulation) if value)
            records.append(
                BundledSample(
                    path=asset.path,
                    role=mapped_role,
                    label=f"{asset.path.name}  ·  IRO {detail or asset.pack}",
                    relative_path=relative,
                )
            )
    except (ImportError, OSError, ValueError):
        # The core Generator remains usable without optional/missing IRO packs.
        pass

    return sorted(
        records,
        key=lambda item: (item.role, item.relative_path.casefold()),
    )


def discover_bundled_breaks(
    root: str | Path | None = None,
) -> list[BundledBreak]:
    """Discover numbered PCM WAV breaks below the samples/Breaks directory.

    Breaks are phrase-length source material, not one-shot kick/snare/hat samples.
    Other sample trees, including Iro entities and drum-kit assets, are not mixed in.
    """
    sample_root = (
        Path(root).expanduser().resolve() if root is not None else SAMPLE_ROOT
    )
    break_root = sample_root / "Breaks"
    if not break_root.is_dir():
        return []

    records: list[BundledBreak] = []
    for path in break_root.rglob("*"):
        if not path.is_file() or path.suffix.casefold() != ".wav":
            continue
        relative_parts = path.relative_to(break_root).parts
        if len(relative_parts) < 2:
            continue
        family = relative_parts[0]
        match = re.search(r"_(\d+)$", path.stem)
        variant = int(match.group(1)) if match else None
        records.append(
            BundledBreak(
                path=path,
                family=family,
                variant=variant,
                relative_path=path.relative_to(sample_root).as_posix(),
            )
        )

    return sorted(
        records,
        key=lambda item: (
            item.family.casefold(),
            item.variant if item.variant is not None else 0,
            item.path.name.casefold(),
        ),
    )


def break_family_counts(root: str | Path | None = None) -> dict[str, int]:
    """Return the number of discovered break recordings in each family."""
    counts: dict[str, int] = {}
    for item in discover_bundled_breaks(root):
        counts[item.family] = counts.get(item.family, 0) + 1
    return dict(sorted(counts.items(), key=lambda pair: pair[0].casefold()))


def default_sample_for_role(
    role: str,
    root: str | Path | None = None,
) -> BundledSample | None:
    """Choose a conservative bundled default while allowing user replacement."""
    choices = discover_bundled_samples(root, role=role)
    if not choices:
        return None
    preferred = [name.casefold() for name in _PREFERRED_NAMES.get(role, ())]
    by_name = {item.path.name.casefold(): item for item in choices}
    for name in preferred:
        if name in by_name:
            return by_name[name]
    return choices[0]


def sample_library_counts(root: str | Path | None = None) -> dict[str, int]:
    """Return discovered sample counts by supported drum role."""
    return {
        role: len(discover_bundled_samples(root, role=role))
        for role in ("kick", "snare", "hat")
    }
