"""M46 wiring of the Performance workspace into the existing desktop shell."""

from reawarp.ui.main_window import MainWindow
from PySide6.QtWidgets import QApplication
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class _Policy:
    profile_id = "ORGANIC"
    provider_id = "integration-test"
    provider_version = "1"

    def propose_action(self, brief, state, snapshot):
        return None


class _Operation:
    operation_id = "integration_noop"
    operation_version = "1"

    def apply(self, project, decision, brief, state, cancel_event=None):
        return project


def _app():
    return QApplication.instance() or QApplication([])


def test_performance_is_mounted_as_an_additional_workspace_without_replacing_existing_pages():
    _app()
    window = MainWindow()

    assert window.workspace_stack.count() == 14
    assert window.workspace_stack.widget(10) is window.performance_page
    assert window._workspace_info[10][0] == "AUTONOMOUS PERFORMANCE"
    assert window.performance_page.start_button.isEnabled() is True
    assert len(window._performance_policy_registry.available_profiles()) == 8
    assert "develop_phrase@1" in window._performance_operation_registry.available_operations()
    assert window.workspace_stack.widget(11) is window.break_listening_lab
    assert window.workspace_stack.widget(12) is window.rhythm_rupture_page
    assert window.workspace_stack.widget(13) is window.vocal_production_page
    assert window._workspace_info[13][0] == "HIRO VOCAL PRODUCTION"

    window._set_workspace(10)
    assert window.workspace_stack.currentWidget() is window.performance_page
    assert window.transport_bar.isVisible() is False
    window.close()


def test_performance_capabilities_are_injected_through_explicit_registries():
    _app()
    window = MainWindow()

    window.register_performance_policy_provider(_Policy())
    assert window.performance_page.start_button.isEnabled() is True
    assert window._performance_policy_registry.resolve("ORGANIC").provider_id == (
        "integration-test"
    )

    window.register_performance_operation_provider(_Operation())
    assert window.performance_page.start_button.isEnabled() is True
    assert window.performance_page.profile_status.text().find("ORGANIC") >= 0
    assert "integration_noop@1" in window.performance_page.operation_status.text()

    window.close()


def test_main_window_registers_all_chemistry_m44_providers_in_real_services():
    _app()
    window = MainWindow()

    assert "polymetric_phase_weave@1" in window._m44_rhythm_registry.available_algorithms()
    assert "rhythmic_rupture_grammar@1" in window._m44_rhythm_registry.available_algorithms()
    assert "break_fragment_genealogy@1" in window._m44_break_registry.available_algorithms()
    assert window._m44_provider_status["rhythm_registered"] is True
    assert window._m44_provider_status["break_registered"] is True

    window.close()
