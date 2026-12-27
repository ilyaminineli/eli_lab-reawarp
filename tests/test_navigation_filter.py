import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from reawarp.ui.navigation import WorkspaceNavigator


def _app():
    return QApplication.instance() or QApplication([])


def test_workspace_filter_is_case_insensitive_and_keeps_indices():
    _app()
    navigator = WorkspaceNavigator([
        ("CREATE", [("Generator", "Generate music", 0), ("Arrangement", "Arrange", 9)]),
        ("SOUND", [("Library", "Browse material", 4)]),
    ])
    navigator.set_filter("  genERATOR ")
    assert navigator.topLevelItem(0).isHidden() is False
    assert navigator.topLevelItem(1).isHidden() is True
    assert navigator._workspace_items[0].isHidden() is False
    assert navigator._workspace_items[9].isHidden() is True
    assert navigator.workspace_count() == 3


def test_workspace_filter_clear_restores_all_groups_and_entries():
    _app()
    navigator = WorkspaceNavigator([
        ("CREATE", [("Generator", "Generate music", 0)]),
        ("SOUND", [("Library", "Browse material", 4)]),
    ])
    navigator.set_filter("no match")
    assert navigator.topLevelItem(0).isHidden()
    assert navigator.topLevelItem(1).isHidden()
    navigator.set_filter("")
    assert navigator.topLevelItem(0).isHidden() is False
    assert navigator.topLevelItem(1).isHidden() is False
    assert navigator._workspace_items[0].isHidden() is False
    assert navigator._workspace_items[4].isHidden() is False
