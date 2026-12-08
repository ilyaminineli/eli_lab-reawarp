import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PySide6 = pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QTableWidgetItem

from reawarp.ui.pages.break_listening_lab import BreakListeningLabPage


class _FakePlayer:
    def __init__(self):
        self.audio = None
        self.sample_rate = None
        self.started = 0
        self.stopped = 0

    def start(self, audio, sample_rate):
        self.audio = np.asarray(audio).copy()
        self.sample_rate = int(sample_rate)
        self.started += 1

    def stop(self):
        self.stopped += 1
        self.audio = None


@pytest.fixture(scope="module")
def qapp():
    application = QApplication.instance()
    if application is None:
        application = QApplication([])
    return application


def _page_with_selected_fragment(qapp):
    player = _FakePlayer()
    page = BreakListeningLabPage(player)
    page._source_audio = np.arange(24, dtype=np.float32).reshape(-1, 1)
    page._source_sample_rate = 8_000
    page._current_audio = (100 + np.arange(24, dtype=np.float32)).reshape(-1, 1)
    page._current_sample_rate = 8_000
    page._selected_track = {
        "mode": "reverse_call",
        "segments": [
            {
                "fragment_id": "fragment-a",
                "short_id": "F01",
                "source_start_frame": 2,
                "source_end_frame": 7,
                "output_start_frame": 8,
                "output_end_frame": 13,
                "gesture": "reversed_answer",
            }
        ],
    }
    page.lineage_table.setRowCount(1)
    page.lineage_table.setItem(0, 0, QTableWidgetItem("F01"))
    page.lineage_table.selectRow(0)
    page._update_fragment_audition_state()
    return page, player


def test_fragment_audition_buttons_enable_for_a_transform_placement(qapp):
    page, _player = _page_with_selected_fragment(qapp)

    assert page.play_source_fragment_button.isEnabled()
    assert page.play_output_fragment_button.isEnabled()
    assert page.play_ab_pair_button.isEnabled()
    page.close()


def test_play_a_uses_original_source_frames_and_source_sample_rate(qapp):
    page, player = _page_with_selected_fragment(qapp)

    page._play_source_fragment()

    np.testing.assert_array_equal(player.audio, np.arange(2, 7, dtype=np.float32))
    assert player.sample_rate == 8_000
    page.close()


def test_play_b_uses_selected_output_placement_frames(qapp):
    page, player = _page_with_selected_fragment(qapp)

    page._play_output_fragment()

    np.testing.assert_array_equal(
        player.audio, np.arange(108, 113, dtype=np.float32)
    )
    assert player.sample_rate == 8_000
    page.close()


def test_a_b_pair_separates_source_and_output_with_a_short_gap(qapp):
    page, player = _page_with_selected_fragment(qapp)

    page._play_ab_pair()

    expected = np.concatenate(
        (
            np.arange(2, 7, dtype=np.float32),
            np.zeros(1_600, dtype=np.float32),
            np.arange(108, 113, dtype=np.float32),
        )
    )
    np.testing.assert_array_equal(player.audio, expected)
    page.close()


def test_repeat_option_repeats_the_selected_a_b_pair_four_times(qapp):
    page, player = _page_with_selected_fragment(qapp)
    page.repeat_audition.setChecked(True)

    page._play_ab_pair()

    source = np.arange(2, 7, dtype=np.float32)
    output = np.arange(108, 113, dtype=np.float32)
    pair = np.concatenate((source, np.zeros(1_600, dtype=np.float32), output))
    np.testing.assert_array_equal(player.audio, np.tile(pair, 4))
    page.close()


def test_a_b_controls_disable_for_the_unchanged_source_reference(qapp):
    page, _player = _page_with_selected_fragment(qapp)
    page._selected_track["mode"] = "source_reference"
    page._update_fragment_audition_state()

    assert not page.play_source_fragment_button.isEnabled()
    assert not page.play_output_fragment_button.isEnabled()
    assert not page.play_ab_pair_button.isEnabled()
    page.close()
