"""HIRO vocal production workspace for the Reawarp desktop application."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSplitter,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from reawarp.score import vocal_events
from reawarp.vocal_production import VocalProductionSession


class VocalProductionPage(QWidget):
    """Inspect locked HIRO phonemes and develop a separate Reawarp accompaniment."""

    importHiroRequested = Signal()
    loadSessionRequested = Signal()
    saveSessionRequested = Signal()
    developRequested = Signal(dict)
    acceptRevisionRequested = Signal(str, str)
    renderRequested = Signal()
    auditionRequested = Signal()
    stopAuditionRequested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._session: VocalProductionSession | None = None
        self._busy = False
        self._render_available = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(9)

        heading = QLabel("HIRO VOCAL PRODUCTION / LOCKED SOURCE → DEVELOPED ACCOMPANIMENT")
        heading.setObjectName("sectionTitle")
        root.addWidget(heading)
        intro = QLabel(
            "Bring a Japanese vocal composition from HIRO into Reawarp. The source lane, "
            "phoneme alignment and original timing remain immutable while Reawarp develops "
            "independent rhythmic, harmonic and textural layers around it."
        )
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        root.addWidget(intro)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        source_panel = QWidget()
        source_layout = QVBoxLayout(source_panel)
        source_layout.setContentsMargins(0, 0, 0, 0)
        source_layout.setSpacing(8)

        source_group = QGroupBox("01 / HIRO SOURCE — LOCKED")
        source_group_layout = QVBoxLayout(source_group)
        source_actions = QHBoxLayout()
        self.import_hiro_button = QPushButton("IMPORT HIRO JSON…")
        self.import_hiro_button.clicked.connect(self.importHiroRequested.emit)
        self.load_session_button = QPushButton("LOAD SESSION…")
        self.load_session_button.clicked.connect(self.loadSessionRequested.emit)
        self.save_session_button = QPushButton("SAVE SESSION…")
        self.save_session_button.clicked.connect(self.saveSessionRequested.emit)
        for button in (
            self.import_hiro_button,
            self.load_session_button,
            self.save_session_button,
        ):
            source_actions.addWidget(button)
        source_group_layout.addLayout(source_actions)

        self.source_title = QLabel("No HIRO source loaded")
        self.source_title.setObjectName("panelSubheading")
        self.source_title.setWordWrap(True)
        source_group_layout.addWidget(self.source_title)
        self.lane_state = QLabel("SOURCE NOT LOADED")
        self.lane_state.setObjectName("sectionTitle")
        source_group_layout.addWidget(self.lane_state)
        self.fingerprint = QLabel("SHA-256  —")
        self.fingerprint.setObjectName("muted")
        self.fingerprint.setWordWrap(True)
        self.fingerprint.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        source_group_layout.addWidget(self.fingerprint)
        self.revision_status = QLabel("REVISION STATUS  —")
        self.revision_status.setObjectName("muted")
        self.revision_status.setWordWrap(True)
        source_group_layout.addWidget(self.revision_status)

        self.vocal_lane = QTableWidget(0, 6)
        self.vocal_lane.setObjectName("hiroVocalLane")
        self.vocal_lane.setHorizontalHeaderLabels(
            ["BEAT", "DURATION", "PITCH", "LYRIC", "PHONEME", "ARTICULATION"]
        )
        self.vocal_lane.verticalHeader().setVisible(False)
        self.vocal_lane.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.vocal_lane.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.vocal_lane.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.vocal_lane.setAlternatingRowColors(False)
        self.vocal_lane.setMinimumHeight(290)
        self.vocal_lane.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.vocal_lane.setColumnWidth(0, 85)
        self.vocal_lane.setColumnWidth(1, 85)
        self.vocal_lane.setColumnWidth(2, 65)
        source_group_layout.addWidget(self.vocal_lane, 1)
        source_layout.addWidget(source_group, 1)

        revision_group = QGroupBox("04 / EXPLICIT VOCAL REVISION")
        revision_layout = QVBoxLayout(revision_group)
        revision_path_row = QHBoxLayout()
        self.revision_path = QLineEdit()
        self.revision_path.setReadOnly(True)
        self.revision_path.setPlaceholderText("Select a revised HIRO interchange file")
        self.select_revision_button = QPushButton("SELECT REVISED HIRO…")
        self.select_revision_button.clicked.connect(self._select_revision)
        revision_path_row.addWidget(self.revision_path, 1)
        revision_path_row.addWidget(self.select_revision_button)
        revision_layout.addLayout(revision_path_row)

        self.revision_reason = QLineEdit()
        self.revision_reason.setPlaceholderText(
            "Reason for revision (for example: corrected phoneme timing)"
        )
        revision_layout.addWidget(self.revision_reason)
        self.confirm_revision = QCheckBox(
            "I explicitly intend to replace the locked HIRO source and its phoneme alignment."
        )
        self.confirm_revision.stateChanged.connect(self._update_actions)
        revision_layout.addWidget(self.confirm_revision)
        self.accept_revision_button = QPushButton("ACCEPT REVISION / INVALIDATE ACCOMPANIMENT")
        self.accept_revision_button.clicked.connect(self._request_revision)
        revision_layout.addWidget(self.accept_revision_button)
        source_layout.addWidget(revision_group)

        production_panel = QWidget()
        production_layout = QVBoxLayout(production_panel)
        production_layout.setContentsMargins(0, 0, 0, 0)
        production_layout.setSpacing(8)

        generation_group = QGroupBox("02 / ACCOMPANIMENT DEVELOPMENT")
        generation_form = QFormLayout(generation_group)
        self.seed = QLineEdit("7318")
        self.seed.setPlaceholderText("Integer or named seed")
        generation_form.addRow("Seed", self.seed)

        self.counterline_policy = QComboBox()
        self.counterline_policy.addItem("Answer in vocal gaps", "answer_gaps")
        self.counterline_policy.addItem("Support under the vocal", "support")
        self.counterline_policy.addItem("No generated counterline", "off")
        self.counterline_policy.currentIndexChanged.connect(
            self._update_counterline_description
        )
        generation_form.addRow("Counterline", self.counterline_policy)

        self.regenerate_layer = QComboBox()
        self.regenerate_layer.addItem("All accompaniment layers", None)
        for role in (
            "kick",
            "snare",
            "hats",
            "synthetic_break",
            "melody",
            "noise_texture",
            "ambience",
            "sample_break",
        ):
            self.regenerate_layer.addItem(role.replace("_", " ").upper(), role)
        generation_form.addRow("Regenerate", self.regenerate_layer)

        self.counterline_description = QLabel()
        self.counterline_description.setObjectName("muted")
        self.counterline_description.setWordWrap(True)
        generation_form.addRow(self.counterline_description)

        self.develop_button = QPushButton("DEVELOP ACCOMPANIMENT")
        self.develop_button.setObjectName("primaryAction")
        self.develop_button.clicked.connect(self._request_development)
        generation_form.addRow(self.develop_button)
        production_layout.addWidget(generation_group)

        layers_group = QGroupBox("03 / REAWARP ACCOMPANIMENT LAYERS")
        layers_layout = QVBoxLayout(layers_group)
        self.layer_summary = QLabel(
            "No accompaniment generated. HIRO remains an independent locked source."
        )
        self.layer_summary.setObjectName("muted")
        self.layer_summary.setWordWrap(True)
        layers_layout.addWidget(self.layer_summary)
        self.accompaniment_layers = QListWidget()
        self.accompaniment_layers.setMinimumHeight(190)
        layers_layout.addWidget(self.accompaniment_layers)
        self.accompaniment_fingerprint = QLabel("ACCOMPANIMENT SOURCE  —")
        self.accompaniment_fingerprint.setObjectName("muted")
        self.accompaniment_fingerprint.setWordWrap(True)
        self.accompaniment_fingerprint.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layers_layout.addWidget(self.accompaniment_fingerprint)
        production_layout.addWidget(layers_group, 1)

        render_group = QGroupBox("05 / RENDER & EXPORT")
        render_layout = QVBoxLayout(render_group)
        render_intro = QLabel(
            "Optionally attach a vocal WAV rendered externally by UTAU/OpenUtau. "
            "It must use the session sample rate; Reawarp will not shift, stretch or resample it."
        )
        render_intro.setObjectName("muted")
        render_intro.setWordWrap(True)
        render_layout.addWidget(render_intro)
        vocal_audio_row = QHBoxLayout()
        self.vocal_audio_path = QLineEdit()
        self.vocal_audio_path.setPlaceholderText("Optional external vocal WAV")
        self.browse_vocal_audio_button = QPushButton("BROWSE…")
        self.browse_vocal_audio_button.clicked.connect(self._select_vocal_audio)
        vocal_audio_row.addWidget(self.vocal_audio_path, 1)
        vocal_audio_row.addWidget(self.browse_vocal_audio_button)
        render_layout.addLayout(vocal_audio_row)
        self.render_button = QPushButton("RENDER / EXPORT REAWARP PROJECT…")
        self.render_button.clicked.connect(self.renderRequested.emit)
        render_layout.addWidget(self.render_button)
        audition_row = QHBoxLayout()
        self.audition_button = QPushButton("AUDITION LAST RENDER")
        self.audition_button.clicked.connect(self.auditionRequested.emit)
        self.stop_audition_button = QPushButton("STOP")
        self.stop_audition_button.clicked.connect(self.stopAuditionRequested.emit)
        audition_row.addWidget(self.audition_button)
        audition_row.addWidget(self.stop_audition_button)
        render_layout.addLayout(audition_row)
        self.render_status = QLabel("No render created.")
        self.render_status.setObjectName("muted")
        self.render_status.setWordWrap(True)
        self.render_status.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        render_layout.addWidget(self.render_status)
        production_layout.addWidget(render_group)

        splitter.addWidget(source_panel)
        splitter.addWidget(production_panel)
        splitter.setSizes([690, 520])
        root.addWidget(splitter, 1)

        self.status = QLabel(
            "Import a HIRO interchange JSON or load an existing vocal production session."
        )
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        root.addWidget(self.status)

        self._update_counterline_description()
        self._update_actions()

    @property
    def session(self) -> VocalProductionSession | None:
        return self._session

    def generation_options(self) -> dict[str, Any]:
        seed_text = self.seed.text().strip() or "7318"
        seed: int | str = (
            int(seed_text)
            if seed_text.lstrip("+-").isdigit()
            else seed_text
        )
        return {
            "seed": seed,
            "counterline_policy": str(self.counterline_policy.currentData()),
            "regenerate": self.regenerate_layer.currentData(),
        }

    def vocal_audio_file(self) -> str | None:
        path = self.vocal_audio_path.text().strip()
        return path or None

    def set_session(
        self,
        session: VocalProductionSession | None,
        *,
        source_name: str | None = None,
    ) -> None:
        previous_fingerprint = (
            self._session.vocal_fingerprint if self._session is not None else None
        )
        self._session = session
        if (
            session is not None
            and previous_fingerprint is not None
            and session.vocal_fingerprint != previous_fingerprint
        ):
            # Never carry a rendered print from an earlier phoneme/note alignment
            # into a revised source session.
            self.vocal_audio_path.clear()
        self.vocal_lane.setRowCount(0)
        self.accompaniment_layers.clear()
        self.revision_path.clear()
        self.confirm_revision.setChecked(False)
        self.revision_reason.clear()
        self.render_status.setText("No render created.")
        self._render_available = False

        if session is None:
            self.source_title.setText("No HIRO source loaded")
            self.lane_state.setText("SOURCE NOT LOADED")
            self.fingerprint.setText("SHA-256  —")
            self.revision_status.setText("REVISION STATUS  —")
            self.layer_summary.setText(
                "No accompaniment generated. HIRO remains an independent locked source."
            )
            self.accompaniment_fingerprint.setText("ACCOMPANIMENT SOURCE  —")
            self._update_actions()
            return

        session.verify_vocal_lock()
        score = session.vocal_score
        events = vocal_events(score)
        title = str(score.title or "Untitled HIRO composition")
        if source_name:
            self.source_title.setText(f"{title}  /  {source_name}")
        else:
            self.source_title.setText(title)
        self.lane_state.setText(
            f"LOCKED HIRO LANE  ·  {len(events)} EVENTS  ·  "
            f"{len({event.voice_id for event in events})} SOURCE VOICES"
        )
        self.fingerprint.setText(f"SHA-256  {session.vocal_fingerprint}")

        revision = session.metadata.get("accepted_vocal_revision")
        if isinstance(revision, dict):
            parent = str(revision.get("parent_fingerprint", "—"))
            reason = str(revision.get("reason", ""))
            self.revision_status.setText(
                "REVISION ACCEPTED · PREVIOUS ACCOMPANIMENT INVALIDATED\n"
                f"Parent fingerprint: {parent}\nReason: {reason or 'not recorded'}"
            )
        else:
            self.revision_status.setText(
                "ORIGINAL HIRO IMPORT · NO SOURCE REVISION ACCEPTED"
            )

        self.vocal_lane.setRowCount(len(events))
        for row, event in enumerate(events):
            parameters = dict(event.parameters or {})
            values = (
                str(event.onset_beats),
                str(event.duration_beats),
                f"{float(event.pitch):g}",
                str(parameters.get("lyric", "")),
                str(parameters.get("phoneme", "")),
                str(event.articulation),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (0, 1, 2):
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                self.vocal_lane.setItem(row, column, item)
        self.vocal_lane.resizeRowsToContents()

        accompaniment = session.accompaniment_score
        if accompaniment is None:
            self.layer_summary.setText(
                "Vocal source is locked. Develop an accompaniment to populate the independent layers."
            )
            self.accompaniment_fingerprint.setText("ACCOMPANIMENT SOURCE  —")
        else:
            role_counts = Counter(event.voice_id for event in accompaniment.events)
            for role, count in sorted(role_counts.items()):
                self.accompaniment_layers.addItem(
                    f"{role.upper():<22} {count:>5} EVENTS"
                )
            self.layer_summary.setText(
                f"{len(accompaniment.events)} accompaniment events · "
                f"{len(role_counts)} independent layers · "
                f"counterline: {session.counterline_policy.replace('_', ' ').upper()}"
            )
            source_fingerprint = str(
                accompaniment.metadata.get("vocal_guidance", {}).get(
                    "source_vocal_fingerprint", session.vocal_fingerprint
                )
            )
            accompaniment_payload = json.dumps(
                accompaniment.to_dict(),
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
            accompaniment_fingerprint = hashlib.sha256(
                accompaniment_payload
            ).hexdigest()
            self.accompaniment_fingerprint.setText(
                f"ACCOMPANIMENT SHA-256  {accompaniment_fingerprint}\n"
                f"DEVELOPED AGAINST HIRO SOURCE  {source_fingerprint}"
            )

        policy_index = self.counterline_policy.findData(session.counterline_policy)
        if policy_index >= 0:
            self.counterline_policy.setCurrentIndex(policy_index)
        last_generation = session.metadata.get("last_generation", {})
        if "seed" in last_generation:
            self.seed.setText(str(last_generation["seed"]))
        self.status.setText(
            "Source fingerprint verified. Vocal notes, Japanese lyrics and phoneme alignment are locked."
        )
        self._update_counterline_description()
        self._update_actions()

    def set_busy(self, busy: bool, message: str = "") -> None:
        self._busy = bool(busy)
        if message:
            self.status.setText(message)
        self._update_actions()

    def set_status(self, message: str) -> None:
        self.status.setText(str(message))

    def set_error(self, message: str) -> None:
        self.status.setText(f"ERROR  ·  {message}")
        self._update_actions()

    def set_rendered(self, directory: str | Path) -> None:
        self._render_available = True
        self.render_status.setText(f"EXPORTED  ·  {Path(directory).expanduser()}")
        self.status.setText("Render completed. The locked HIRO source and session remain unchanged.")
        self._update_actions()

    def _update_counterline_description(self, *_args: object) -> None:
        descriptions = {
            "answer_gaps": (
                "Answer gaps: Reawarp withholds generated melody notes where the vocal is active."
            ),
            "support": (
                "Support: Reawarp softens generated melody notes under active vocal phrases."
            ),
            "off": (
                "Off: no generated melodic counterline; drums, bass and textures remain available."
            ),
        }
        self.counterline_description.setText(
            descriptions.get(str(self.counterline_policy.currentData()), "")
        )

    def _select_revision(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select revised HIRO interchange",
            "",
            "HIRO interchange JSON (*.json);;JSON files (*.json)",
        )
        if path:
            self.revision_path.setText(path)
            self.confirm_revision.setChecked(False)
            self._update_actions()

    def _select_vocal_audio(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select rendered HIRO vocal audio",
            "",
            "WAV audio (*.wav);;All files (*)",
        )
        if path:
            self.vocal_audio_path.setText(path)

    def _request_revision(self) -> None:
        path = self.revision_path.text().strip()
        if not path or not self.confirm_revision.isChecked():
            return
        self.acceptRevisionRequested.emit(
            path,
            self.revision_reason.text().strip() or "explicit HIRO vocal revision",
        )

    def _request_development(self) -> None:
        if self._session is not None and not self._busy:
            self.developRequested.emit(self.generation_options())

    def _update_actions(self, *_args: object) -> None:
        has_session = self._session is not None
        has_accompaniment = bool(
            has_session and self._session and self._session.has_accompaniment
        )
        enabled = not self._busy
        self.import_hiro_button.setEnabled(enabled)
        self.load_session_button.setEnabled(enabled)
        self.save_session_button.setEnabled(enabled and has_session)
        self.develop_button.setEnabled(enabled and has_session)
        self.render_button.setEnabled(enabled and has_accompaniment)
        self.audition_button.setEnabled(enabled and self._render_available)
        self.stop_audition_button.setEnabled(enabled and self._render_available)
        self.select_revision_button.setEnabled(enabled and has_session)
        self.accept_revision_button.setEnabled(
            enabled
            and has_session
            and bool(self.revision_path.text().strip())
            and self.confirm_revision.isChecked()
        )
        self.browse_vocal_audio_button.setEnabled(enabled and has_session)
