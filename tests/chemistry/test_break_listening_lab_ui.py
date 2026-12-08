"""Offscreen smoke tests for the CHEM-03 Qt listening workspace."""

from reawarp.ui.pages.break_listening_lab import BreakListeningLabPage
from PySide6.QtWidgets import QApplication
import pytest
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


pytest.importorskip("PySide6")
pytest.importorskip("pyqtgraph")


class _Player:
    def start(self, *_args, **_kwargs):
        raise RuntimeError("Playback is not part of this UI smoke test.")

    def stop(self):
        pass


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance()
    if instance is None:
        instance = QApplication([])
    return instance


def test_listening_workspace_loads_the_bundled_break_collection(app):
    page = BreakListeningLabPage(_Player())

    assert page.track_list.count() == 0
    assert not page.play_button.isEnabled()
    assert not page.open_report_button.isEnabled()
    assert not page.open_folder_button.isEnabled()
    assert "WAV" in page.source_path.placeholderText().upper()
    assert page.bundled_source.count() == 86
    assert page._source_path is not None
    assert page._source_path.name == "org_2_1.wav"
    assert page._source_catalog == {
        "collection": "samples/Breaks",
        "family": "org_2",
        "variant": 1,
        "relative_path": "Breaks/org_2/org_2_1.wav",
    }
    assert page.render_button.isEnabled()
    assert "85 pre-recorded WAVs" in page.bundled_collection_summary.text()

    page.close()


def test_bundled_selection_updates_family_provenance_and_default_output(app):
    page = BreakListeningLabPage(_Player())
    target = next(
        item for item in page._bundled_breaks if item.family == "warp_1")
    index = page.bundled_source.findData(str(target.path))

    assert index > 0
    page.bundled_source.setCurrentIndex(index)

    assert page._source_path == target.path
    assert page._source_catalog == target.catalog_metadata()
    assert page.output_path.text().endswith(target.path.stem)

    page.close()


def test_external_wav_import_clears_bundled_provenance(app, monkeypatch, tmp_path):
    from reawarp.ui.pages import break_listening_lab

    custom = tmp_path / "external_break.wav"
    custom.write_bytes(b"external placeholder")
    monkeypatch.setattr(
        break_listening_lab.QFileDialog,
        "getOpenFileName",
        lambda *_args, **_kwargs: (str(custom), ""),
    )
    page = BreakListeningLabPage(_Player())

    page._choose_source()

    assert page._source_path == custom.resolve()
    assert page._source_catalog is None
    assert page.bundled_source.currentIndex() == 0

    page.close()


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("4312", 4312),
        ("-12", -12),
        ("  seed-a  ", "seed-a"),
    ],
)
def test_seed_field_preserves_integer_or_text_identity(app, value, expected):
    assert BreakListeningLabPage._parse_seed(value) == expected


def test_seed_field_rejects_an_empty_seed(app):
    with pytest.raises(ValueError, match="reproducible root seed"):
        BreakListeningLabPage._parse_seed("   ")
