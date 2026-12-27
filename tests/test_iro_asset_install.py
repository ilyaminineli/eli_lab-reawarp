"""Tests for safe, local-only IRO payload installation."""

from __future__ import annotations

import hashlib
from pathlib import Path
from types import SimpleNamespace

from scripts.install_iro_assets import install_iro_assets


def _asset(pack: str, relative_path: str, expected_sha256: str = ""):
    return SimpleNamespace(
        asset_id=f"{pack}:{relative_path}",
        pack=pack,
        relative_path=relative_path,
        sha256=expected_sha256,
    )


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_dry_run_reports_verified_and_unverified_without_copying(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    relative_verified = "kit/kick.wav"
    relative_unverified = "events/metal.wav"

    verified_source = source / "experimental-drum-kit-211" / relative_verified
    unverified_source = source / "sound-fx-211" / relative_unverified
    verified_source.parent.mkdir(parents=True)
    unverified_source.parent.mkdir(parents=True)
    verified_source.write_bytes(b"verified audio bytes")
    unverified_source.write_bytes(b"unverified audio bytes")

    assets = [
        _asset(
            "experimental-drum-kit-211",
            relative_verified,
            _digest(verified_source),
        ),
        _asset("sound-fx-211", relative_unverified),
    ]
    report = install_iro_assets(
        assets,
        source_root=source,
        destination_root=destination,
        apply=False,
    )

    assert report["summary"]["planned_verified"] == 1
    assert report["summary"]["planned_unverified"] == 1
    assert not (destination / "experimental-drum-kit-211" / relative_verified).exists()
    assert not (destination / "sound-fx-211" / relative_unverified).exists()


def test_install_copies_verified_and_unverified_payloads_without_modifying_source(
    tmp_path,
):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    relative_verified = "kit/kick.wav"
    relative_unverified = "entities/family/entity.wav"

    verified_source = source / "experimental-drum-kit-211" / relative_verified
    unverified_source = source / relative_unverified
    verified_source.parent.mkdir(parents=True)
    unverified_source.parent.mkdir(parents=True)
    verified_source.write_bytes(b"verified wav")
    unverified_source.write_bytes(b"legacy wav")

    assets = [
        _asset(
            "experimental-drum-kit-211",
            relative_verified,
            _digest(verified_source),
        ),
        _asset("entities", relative_unverified),
    ]
    report = install_iro_assets(
        assets,
        source_root=source,
        destination_root=destination,
        apply=True,
    )

    copied_verified = destination / "experimental-drum-kit-211" / relative_verified
    copied_unverified = destination / relative_unverified
    assert report["summary"]["installed_verified"] == 1
    assert report["summary"]["installed_unverified"] == 1
    assert copied_verified.read_bytes() == verified_source.read_bytes()
    assert copied_unverified.read_bytes() == unverified_source.read_bytes()
    assert verified_source.exists() and unverified_source.exists()


def test_hash_mismatch_is_rejected_before_any_copy(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source_file = source / "sound-lab-211" / "one-shots" / "synth.wav"
    source_file.parent.mkdir(parents=True)
    source_file.write_bytes(b"unexpected audio")
    report = install_iro_assets(
        [_asset("sound-lab-211", "one-shots/synth.wav", "0" * 64)],
        source_root=source,
        destination_root=destination,
        apply=True,
    )

    assert report["summary"]["manifest_hash_mismatch"] == 1
    assert not (destination / "sound-lab-211" / "one-shots" / "synth.wav").exists()


def test_existing_conflicting_destination_is_never_overwritten(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    relative = "kit/snare.wav"
    source_file = source / "experimental-drum-kit-211" / relative
    destination_file = destination / "experimental-drum-kit-211" / relative
    source_file.parent.mkdir(parents=True)
    destination_file.parent.mkdir(parents=True)
    source_file.write_bytes(b"manifested source")
    destination_file.write_bytes(b"local user content")
    report = install_iro_assets(
        [
            _asset(
                "experimental-drum-kit-211",
                relative,
                _digest(source_file),
            )
        ],
        source_root=source,
        destination_root=destination,
        apply=True,
    )

    assert report["summary"]["destination_conflict"] == 1
    assert destination_file.read_bytes() == b"local user content"


def test_matching_existing_file_is_idempotent_but_unhashed_remains_unverified(
    tmp_path,
):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    relative = "events/texture.wav"
    source_file = source / "sound-fx-211" / relative
    destination_file = destination / "sound-fx-211" / relative
    source_file.parent.mkdir(parents=True)
    destination_file.parent.mkdir(parents=True)
    source_file.write_bytes(b"same local audio")
    destination_file.write_bytes(b"same local audio")

    report = install_iro_assets(
        [_asset("sound-fx-211", relative)],
        source_root=source,
        destination_root=destination,
        apply=True,
    )

    assert report["summary"]["already_present_unverified"] == 1


def test_path_traversal_is_rejected(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source.mkdir()
    report = install_iro_assets(
        [_asset("sound-fx-211", "../outside.wav")],
        source_root=source,
        destination_root=destination,
        apply=True,
    )

    assert report["summary"]["unsafe_source_path"] == 1
    assert report["error_count"] == 1


def test_iro_root_environment_override_controls_all_manifest_loaders(tmp_path):
    from reawarp.samples.iro import _resolve_iro_root

    custom_root = tmp_path / "managed" / "iro-assets"
    resolved = _resolve_iro_root({"REAWARP_IRO_ROOT": str(custom_root)})
    assert resolved == custom_root.resolve()


def test_iro_root_defaults_to_repository_sample_location_when_unset():
    from reawarp.samples.iro import _resolve_iro_root

    resolved = _resolve_iro_root({})
    assert resolved.name == "Iro"
    assert resolved.parent.name == "samples"
