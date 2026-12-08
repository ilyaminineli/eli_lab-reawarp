"""M46 thin Qt workspace for autonomous performance sessions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from PySide6.QtCore import Qt, Signal, QObject
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from reawarp.composition.brief import BRIEF_ROLES
from reawarp.composition.performance import (
    PERFORMANCE_PROFILES,
    PerformanceBrief,
    PerformanceDecision,
    PerformanceState,
)
from reawarp.config import GenerationConfig


class PerformanceProgressBridge(QObject):
    """Queue immutable worker progress snapshots safely onto the GUI thread."""

    updated = Signal(object, object)


class PerformancePage(QWidget):
    """Configure, monitor, cancel, resume and explicitly promote a performance."""

    startRequested = Signal(dict)
    cancelRequested = Signal()
    resumeRequested = Signal(str)
    auditionRequested = Signal()
    promoteRequested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._available_profiles: set[str] = set()
        self._available_operations: tuple[str, ...] = ()
        self._source_available = False
        self._busy = False
        self._last_state: PerformanceState | None = None
        self._last_result: Any | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(9)

        heading = QLabel("AUTONOMOUS PERFORMANCE / POLICY → DECISION → RENDER")
        heading.setObjectName("sectionTitle")
        root.addWidget(heading)
        intro = QLabel(
            "Offline composition: no sound plays while the session is generating. "
            "Policies develop Score-native phrases, render selected changes and preserve "
            "a decision history. When finished, use AUDITION OUTPUT to hear the result; "
            "PROMOTE OUTPUT TO PROJECT is a separate action."
        )
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        root.addWidget(intro)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        setup = QWidget()
        setup_layout = QVBoxLayout(setup)
        setup_layout.setContentsMargins(0, 0, 0, 0)

        session_group = QGroupBox("SESSION / SOURCE / BOUNDS")
        session_form = QFormLayout(session_group)
        self.title = QLineEdit("Untitled performance")
        session_form.addRow("Title", self.title)

        self.source_mode = QComboBox()
        self.source_mode.addItem("FROM SCRATCH", "from_scratch")
        self.source_mode.addItem("FROM EXISTING PROJECT", "from_material")
        self.source_mode.currentIndexChanged.connect(self._source_mode_changed)
        session_form.addRow("Source mode", self.source_mode)

        self.profile = QComboBox()
        for profile in sorted(PERFORMANCE_PROFILES):
            self.profile.addItem(profile, profile)
        self.profile.setCurrentText("ORGANIC")
        self.profile.currentIndexChanged.connect(self._update_readiness)
        session_form.addRow("Behaviour profile", self.profile)

        self.bpm = QDoubleSpinBox()
        self.bpm.setRange(60.0, 220.0)
        self.bpm.setDecimals(1)
        self.bpm.setSingleStep(0.5)
        self.bpm.setValue(137.0)
        session_form.addRow("Tempo / BPM", self.bpm)

        self.duration = QDoubleSpinBox()
        self.duration.setRange(5.0, 180.0)
        self.duration.setDecimals(1)
        self.duration.setSingleStep(1.0)
        self.duration.setValue(30.0)
        self.duration.setToolTip(
            "Offline session duration, capped at 180 seconds.")
        session_form.addRow("Duration / sec", self.duration)

        self.seed = QSpinBox()
        self.seed.setRange(0, 2_147_483_647)
        self.seed.setValue(417)
        session_form.addRow("Root seed", self.seed)
        setup_layout.addWidget(session_group)

        macro_group = QGroupBox("PERFORMANCE MACROS / 0–1")
        macro_form = QFormLayout(macro_group)
        self.chaos = self._macro_control(0.35)
        self.density = self._macro_control(0.55)
        self.mutation = self._macro_control(0.45)
        self.space = self._macro_control(0.7)
        macro_form.addRow("CHAOS", self.chaos)
        macro_form.addRow("DENSITY", self.density)
        macro_form.addRow("MUTATION", self.mutation)
        macro_form.addRow("SPACE", self.space)
        setup_layout.addWidget(macro_group)

        constraints_group = QGroupBox("PROTECTED MUSICAL MATERIAL")
        constraints_layout = QVBoxLayout(constraints_group)
        constraints_layout.addWidget(QLabel("Lock roles for the full session"))
        self.locked_roles = QListWidget()
        self.locked_roles.setMaximumHeight(125)
        for role in sorted(BRIEF_ROLES):
            item = QListWidgetItem(str(role).upper())
            item.setData(Qt.ItemDataRole.UserRole, str(role))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.locked_roles.addItem(item)
        constraints_layout.addWidget(self.locked_roles)

        self.pinned_motifs = QLineEdit()
        self.pinned_motifs.setPlaceholderText("motif IDs, comma separated")
        constraints_layout.addWidget(QLabel("Preserve motif identity"))
        constraints_layout.addWidget(self.pinned_motifs)

        self.frozen_phrases = QLineEdit()
        self.frozen_phrases.setPlaceholderText("phrase IDs, comma separated")
        constraints_layout.addWidget(QLabel("Freeze phrases"))
        constraints_layout.addWidget(self.frozen_phrases)
        setup_layout.addWidget(constraints_group)

        checkpoint_group = QGroupBox("CHECKPOINT / RESUME")
        checkpoint_layout = QVBoxLayout(checkpoint_group)
        path_row = QHBoxLayout()
        self.checkpoint_path = QLineEdit()
        self.checkpoint_path.setPlaceholderText(
            "Default: ~/Reawarp/performances/<session-id>"
        )
        self.browse_checkpoint_button = QPushButton("BROWSE…")
        self.browse_checkpoint_button.clicked.connect(self._browse_checkpoint)
        path_row.addWidget(self.checkpoint_path, 1)
        path_row.addWidget(self.browse_checkpoint_button)
        checkpoint_layout.addLayout(path_row)
        setup_layout.addWidget(checkpoint_group)
        setup_layout.addStretch(1)

        monitor = QWidget()
        monitor_layout = QVBoxLayout(monitor)
        monitor_layout.setContentsMargins(0, 0, 0, 0)

        capabilities_group = QGroupBox(
            "AVAILABLE POLICY / EXECUTION PROVIDERS")
        capabilities_layout = QVBoxLayout(capabilities_group)
        self.capabilities_status = QLabel()
        self.capabilities_status.setWordWrap(True)
        self.capabilities_status.setObjectName("muted")
        capabilities_layout.addWidget(self.capabilities_status)
        self.profile_status = QLabel()
        self.profile_status.setWordWrap(True)
        self.profile_status.setObjectName("muted")
        capabilities_layout.addWidget(self.profile_status)
        self.operation_status = QLabel()
        self.operation_status.setWordWrap(True)
        self.operation_status.setObjectName("muted")
        capabilities_layout.addWidget(self.operation_status)
        monitor_layout.addWidget(capabilities_group)

        state_group = QGroupBox("LIVE SESSION STATE")
        state_form = QFormLayout(state_group)
        self.session_status = QLabel("IDLE")
        self.revision_status = QLabel("—")
        self.decision_status = QLabel("0")
        self.position_status = QLabel("0 beats")
        self.section_status = QLabel("—")
        self.phrase_status = QLabel("—")
        state_form.addRow("State", self.session_status)
        state_form.addRow("Revision", self.revision_status)
        state_form.addRow("Decisions", self.decision_status)
        state_form.addRow("Position", self.position_status)
        state_form.addRow("Section", self.section_status)
        state_form.addRow("Phrase", self.phrase_status)
        monitor_layout.addWidget(state_group)

        history_group = QGroupBox("DECISION HISTORY / AUDIT TRAIL")
        history_layout = QVBoxLayout(history_group)
        self.decision_history = QListWidget()
        history_layout.addWidget(self.decision_history, 1)
        monitor_layout.addWidget(history_group, 1)

        self.status = QLabel(
            "Built-in musical policies are available when the desktop session starts."
        )
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        monitor_layout.addWidget(self.status)

        actions = QHBoxLayout()
        self.start_button = QPushButton("START PERFORMANCE")
        self.start_button.clicked.connect(self._start)
        self.cancel_button = QPushButton("CANCEL SESSION")
        self.cancel_button.clicked.connect(self.cancelRequested.emit)
        self.cancel_button.setEnabled(False)
        self.resume_button = QPushButton("RESUME CHECKPOINT")
        self.resume_button.clicked.connect(self._resume)
        self.audition_button = QPushButton("AUDITION OUTPUT")
        self.audition_button.clicked.connect(self.auditionRequested.emit)
        self.audition_button.setEnabled(False)
        self.promote_button = QPushButton("PROMOTE OUTPUT TO PROJECT")
        self.promote_button.clicked.connect(self.promoteRequested.emit)
        self.promote_button.setEnabled(False)
        for button in (
            self.start_button,
            self.cancel_button,
            self.resume_button,
            self.audition_button,
            self.promote_button,
        ):
            actions.addWidget(button)
        monitor_layout.addLayout(actions)

        splitter.addWidget(setup)
        splitter.addWidget(monitor)
        splitter.setSizes([440, 650])
        root.addWidget(splitter, 1)

        self.set_capabilities((), ())
        self.set_source_available(False)

    @staticmethod
    def _macro_control(value: float) -> QDoubleSpinBox:
        control = QDoubleSpinBox()
        control.setRange(0.0, 1.0)
        control.setDecimals(2)
        control.setSingleStep(0.05)
        control.setValue(value)
        return control

    def set_capabilities(
        self,
        available_profiles: Iterable[str],
        available_operations: Iterable[str],
    ) -> None:
        self._available_profiles = {
            str(item).strip().upper() for item in available_profiles
        }
        self._available_operations = tuple(
            sorted({str(item).strip()
                   for item in available_operations if str(item).strip()})
        )
        missing_profiles = sorted(
            PERFORMANCE_PROFILES - self._available_profiles)
        self.profile_status.setText(
            "POLICY PROFILES: "
            + (
                ", ".join(sorted(self._available_profiles))
                if self._available_profiles else "NONE REGISTERED"
            )
            + (
                "  ·  UNAVAILABLE: " + ", ".join(missing_profiles)
                if missing_profiles else ""
            )
        )
        self.operation_status.setText(
            "EXECUTION OPERATIONS: "
            + (
                ", ".join(self._available_operations)
                if self._available_operations else "NONE REGISTERED"
            )
        )
        if not self._available_profiles:
            self.capabilities_status.setText(
                "No compatible built-in or external musical policy is registered. "
                "Autonomous generation is disabled."
            )
        elif not self._available_operations:
            self.capabilities_status.setText(
                "Musical policies are present, but no compatible production operation is registered. "
                "The machine will not substitute placeholder mutations."
            )
        else:
            self.capabilities_status.setText(
                "Policy and execution providers are registered. Session start is enabled when source requirements are met."
            )
        self._update_readiness()

    def _source_mode_changed(self, *_args: Any) -> None:
        """Prevent an unavailable from-material mode being selected."""
        if (
            self.source_mode.currentData() == "from_material"
            and not self._source_available
        ):
            scratch_index = self.source_mode.findData("from_scratch")
            if scratch_index >= 0:
                self.source_mode.setCurrentIndex(scratch_index)
                self.status.setText(
                    "Load a project before starting from existing material."
                )
                return
        self._update_readiness()

    def set_source_available(self, available: bool) -> None:
        self._source_available = bool(available)
        index = self.source_mode.findData("from_material")
        if index >= 0:
            model = self.source_mode.model()
            item = model.item(index)
            if item is not None:
                item.setEnabled(self._source_available)
        if not self._source_available and self.source_mode.currentData() == "from_material":
            self.source_mode.setCurrentIndex(0)
        self._update_readiness()

    def brief_payload(self) -> dict[str, Any]:
        """Return a fully validated, JSON-safe brief payload for MainWindow."""
        roles = tuple(sorted(BRIEF_ROLES))
        locked = tuple(
            str(self.locked_roles.item(index).data(Qt.ItemDataRole.UserRole))
            for index in range(self.locked_roles.count())
            if self.locked_roles.item(index).checkState() == Qt.CheckState.Checked
        )
        base_config = GenerationConfig(
            bpm=float(self.bpm.value()),
            duration=float(self.duration.value()),
            seed=int(self.seed.value()),
        )
        return {
            "title": self.title.text().strip() or "Untitled performance",
            "profile": str(self.profile.currentData()),
            "seed": int(self.seed.value()),
            "base_config": base_config.to_dict(),
            "duration_seconds": float(self.duration.value()),
            "tempo_bounds": [60.0, 220.0],
            "chaos": float(self.chaos.value()),
            "density": float(self.density.value()),
            "mutation": float(self.mutation.value()),
            "space": float(self.space.value()),
            "source_mode": str(self.source_mode.currentData()),
            "output_roles": list(roles),
            "locked_roles": list(locked),
            "pinned_motif_ids": self._split_ids(self.pinned_motifs.text()),
            "frozen_phrase_ids": self._split_ids(self.frozen_phrases.text()),
            "max_sections": 32,
            "max_decisions": 256,
        }

    @staticmethod
    def _split_ids(value: str) -> list[str]:
        return list(dict.fromkeys(
            item.strip() for item in str(value).split(",") if item.strip()
        ))

    def set_busy(self, busy: bool, message: str = "") -> None:
        self._busy = bool(busy)
        self.start_button.setEnabled(not self._busy and self._can_start())
        self.cancel_button.setEnabled(self._busy)
        self.resume_button.setEnabled(not self._busy and self._can_resume())
        self.browse_checkpoint_button.setEnabled(not self._busy)
        if message:
            self.status.setText(str(message))

    def set_state(
        self,
        state: PerformanceState,
        decision: PerformanceDecision | None = None,
    ) -> None:
        self._last_state = state
        self.session_status.setText(state.status.replace("_", " ").upper())
        self.revision_status.setText(str(state.revision))
        self.decision_status.setText(str(state.decision_index))
        self.position_status.setText(f"{state.position_beats} beats")
        self.section_status.setText(state.current_section_id or "—")
        self.phrase_status.setText(state.current_phrase_id or "—")
        if decision is not None:
            self.add_decision(decision)

    def add_decision(self, decision: PerformanceDecision) -> None:
        line = (
            f"{decision.decision_index:03d}  "
            f"{decision.operation}@{decision.operation_version}  ·  "
            f"{decision.target_kind}:{decision.target_id or 'session'}  ·  "
            f"{decision.outcome.upper()}  ·  seed {decision.seed}"
        )
        item = QListWidgetItem(line)
        item.setToolTip(decision.reason)
        # Qt's QVariant conversion narrows Python integers to signed int64.
        # Performance seeds are intentionally non-negative Python integers and
        # may exceed that range, so keep the complete payload as JSON text.
        item.setData(
            Qt.ItemDataRole.UserRole,
            json.dumps(
                decision.to_dict(),
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ),
        )
        self.decision_history.addItem(item)
        self.decision_history.scrollToBottom()

    def set_result(self, result: Any) -> None:
        self._last_result = result
        self.set_state(result.state)
        self.decision_history.clear()
        for decision in result.record.decisions:
            self.add_decision(decision)
        if result.checkpoint_path is not None:
            self.checkpoint_path.setText(
                str(Path(result.checkpoint_path).parent.parent))
        self.audition_button.setEnabled(
            result.state.status in {"completed", "cancelled"}
        )
        self.promote_button.setEnabled(result.state.status == "completed")
        checkpoint_error = getattr(result, "checkpoint_error", None)
        if checkpoint_error:
            message = (
                f"PERFORMANCE {result.state.status.upper()}  ·  "
                f"{len(result.record.decisions)} committed decision(s)  ·  "
                "audio result retained in memory, but checkpoint was NOT saved. "
                "Choose another checkpoint drive or free disk space. "
                f"Storage error: {checkpoint_error}  ·  "
                "Use AUDITION OUTPUT to listen now."
            )
        else:
            message = (
                f"PERFORMANCE {result.state.status.upper()}  ·  "
                f"{len(result.record.decisions)} committed decision(s)  ·  "
                f"{result.state.stop_reason or 'no stop reason recorded'}  ·  "
                "offline render ready; use AUDITION OUTPUT to listen."
            )
        self.status.setText(message)
        self.set_busy(False)

    def set_error(self, message: str) -> None:
        self.set_busy(False)
        self.status.setText(str(message))

    def set_initial_state(self, state: PerformanceState) -> None:
        self.decision_history.clear()
        self._last_result = None
        self.audition_button.setEnabled(False)
        self.promote_button.setEnabled(False)
        self.set_state(state)

    def _can_start(self) -> bool:
        profile = str(self.profile.currentData() or "").upper()
        source_ready = (
            self.source_mode.currentData() != "from_material"
            or self._source_available
        )
        return (
            profile in self._available_profiles
            and bool(self._available_operations)
            and source_ready
        )

    def _can_resume(self) -> bool:
        path = Path(self.checkpoint_path.text().strip()).expanduser()
        return path.is_dir() and (
            (path / "latest.json").is_file()
            or (path / "checkpoint.json").is_file()
        )

    def _update_readiness(self, *_args: Any) -> None:
        if not hasattr(self, "start_button"):
            return
        self.start_button.setEnabled(not self._busy and self._can_start())
        self.resume_button.setEnabled(not self._busy and self._can_resume())
        if self.profile.currentData() not in self._available_profiles:
            self.status.setText(
                f"{self.profile.currentText()} policy unavailable. Register its chemistry provider to enable this profile."
            )
        elif not self._available_operations:
            self.status.setText(
                "No production execution operations are registered. No fallback algorithm will be used."
            )
        elif self.source_mode.currentData() == "from_material" and not self._source_available:
            self.status.setText(
                "Load a project before starting from existing material.")

    def _browse_checkpoint(self) -> None:
        start = self.checkpoint_path.text().strip() or str(Path.home())
        path = QFileDialog.getExistingDirectory(
            self, "Choose Performance checkpoint folder", start
        )
        if path:
            self.checkpoint_path.setText(path)
            self._update_readiness()

    def _start(self) -> None:
        if self._busy or not self._can_start():
            self._update_readiness()
            return
        try:
            payload = self.brief_payload()
            # Reuse the domain validator before sending data to the controller.
            preview = dict(payload)
            preview["performance_id"] = "performance-ui-validation"
            if preview.get("source_mode") == "from_material":
                # MainWindow injects the real fingerprint from the loaded project.
                # This placeholder is only for local shape/range validation.
                preview["source_project_fingerprint"] = "0" * 64
            PerformanceBrief.from_dict(preview)
        except Exception as exc:
            self.set_error(f"Invalid performance setup: {exc}")
            return
        payload["checkpoint_path"] = self.checkpoint_path.text().strip()
        self.startRequested.emit(payload)

    def _resume(self) -> None:
        if self._busy or not self._can_resume():
            return
        self.resumeRequested.emit(
            str(Path(self.checkpoint_path.text()).expanduser()))
