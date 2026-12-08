"""Offscreen smoke tests for the CHEM-03 Qt listening workspace."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pyqtgraph")

from PySide6.QtWidgets import QApplication

from reawarp.ui.pages.break_listening_lab import BreakListeningLabPage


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


def test_listening_workspace_starts_in_a_safe_empty_state(app):
    page = BreakListeningLabPage(_Player())

    assert page.track_list.count() == 0
    assert not page.render_button.isEnabled()
    assert not page.play_button.isEnabled()
    assert not page.open_report_button.isEnabled()
    assert not page.open_folder_button.isEnabled()
    assert "SOURCE BREAK" in page.source_path.placeholderText().upper()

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
