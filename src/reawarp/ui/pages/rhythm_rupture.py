"""Qt workspace for CHEM-02 polymetric rhythm and CHEM-03 rupture research.

The page exposes the existing research algorithms and auditions comparisons through
Reawarp's canonical ScoreRenderer. It does not create a second event model or synth.
"""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from typing import Any, Sequence

import numpy as np
from PySide6.QtCore import Qt, QThreadPool, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from reawarp.composition.rhythm_research import (
    ALGORITHM_ID as POLYMETRIC_ALGORITHM_ID,
    ALGORITHM_VERSION as POLYMETRIC_ALGORITHM_VERSION,
    PolymetricLayer,
    PolymetricWeaveResult,
    build_polymetric_weave,
)
from reawarp.composition.rupture_research import (
    RUPTURE_ALGORITHM_ID,
    RUPTURE_ALGORITHM_VERSION,
)
from reawarp.composition.arrangement import ArrangementPlan
from reawarp.composition.experimental_material import (
    list_experimental_material_reviews,
    list_experimental_materials,
    replay_experimental_material,
)
from reawarp.composition.phrases import PhrasePlan
from reawarp.composition.rupture_research import (
    RuptureResult,
    compose_rhythmic_rupture,
)
from reawarp.core.random_streams import derive_seed
from reawarp.mathematics.rhythms import euclidean_rhythm
from reawarp.score.events import MusicalEvent
from reawarp.score.model import Score
from reawarp.score.render import ScoreRenderer
from reawarp.score.time import MeterMap, TempoMap, TempoPoint, as_fraction
from reawarp.ui.widgets.audio_preview import AudioPreview
from reawarp.ui.workers import CancellableRenderWorker

SAMPLE_RATE = 48_000
LAYER_HEADERS = (
    "VOICE", "CYCLE", "STEPS", "PULSES", "PHASE", "DRIFT",
    "DROPOUT", "GHOST P", "GHOST CAP",
)
DEFAULT_LAYERS = (
    ("kick", "4", "16", "4", "0", "0", "0", "0", "0"),
    ("snare", "5", "10", "3", "1/4", "1/8", "0.08", "0", "0"),
    ("hat", "7/2", "14", "7", "0", "0", "0.04", "0.12", "2"),
)
VOICE_TUNING = {
    "kick": {"frequency_hz": 54.0, "noise_mix": 0.08, "decay_seconds": 0.24},
    "snare": {"frequency_hz": 185.0, "noise_mix": 0.74, "decay_seconds": 0.11},
    "hat": {"frequency_hz": 7_200.0, "noise_mix": 1.0, "decay_seconds": 0.045},
    "break": {"frequency_hz": 115.0, "noise_mix": 0.45, "decay_seconds": 0.10},
}


def parse_seed(value: str) -> int | str:
    text = str(value).strip()
    if not text:
        raise ValueError("Enter a reproducible integer or text seed.")
    return int(text) if text.lstrip("-+").isdigit() else text


def parse_fraction(value: str, field_name: str, *, positive: bool = False) -> Fraction:
    try:
        result = as_fraction(str(value).strip())
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError(
            f"{field_name} must be a rational beat value, such as 4 or 7/2."
        ) from exc
    if positive and result <= 0:
        raise ValueError(f"{field_name} must be positive.")
    return result


def make_layers(rows: Sequence[dict[str, Any]], *, static: bool = False) -> tuple[PolymetricLayer, ...]:
    layers = []
    for row in rows:
        voice = str(row["voice_id"])
        steps = int(row["steps_per_cycle"])
        pulses = int(row["pulses"])
        anchors: tuple[int, ...] = ()
        if voice == "kick" and pulses:
            active = tuple(
                index for index, hit in enumerate(euclidean_rhythm(pulses, steps))
                if hit
            )
            if active:
                anchors = tuple(sorted({active[0], active[len(active) // 2]}))
        layers.append(
            PolymetricLayer(
                voice_id=voice,
                cycle_beats=parse_fraction(
                    str(row["cycle_beats"]), f"{voice} cycle", positive=True),
                steps_per_cycle=steps,
                pulses=pulses,
                phase_beats=parse_fraction(
                    str(row["phase_beats"]), f"{voice} phase"),
                phase_drift_per_cycle=(
                    Fraction(0) if static else parse_fraction(
                        str(row["phase_drift_per_cycle"]
                            ), f"{voice} phase drift"
                    )
                ),
                duration_beats=Fraction(1, 8),
                velocity={"kick": 0.92, "snare": 0.76,
                          "hat": 0.58}.get(voice, 0.68),
                accent_step_indices=anchors,
                protected_step_indices=anchors,
                accent_boost=0.08,
                dropout_probability=(
                    0.0 if static else float(row["dropout_probability"])
                ),
                ghost_probability=(
                    0.0 if static else float(row["ghost_probability"])
                ),
                ghost_velocity_scale=0.38,
                max_ghosts_per_cycle=(
                    0 if static else int(row["max_ghosts_per_cycle"])
                ),
            )
        )
    if not layers:
        raise ValueError("At least one rhythmic layer is required.")
    return tuple(layers)


def slice_tempo_map(tempo_map: TempoMap, start: Fraction) -> TempoMap:
    """Shift a source tempo map so its selected start beat becomes beat zero."""
    points = tuple(tempo_map.points)
    active_index = 0
    for index, point in enumerate(points):
        if point.at_beats <= start:
            active_index = index
        else:
            break
    active = points[active_index]
    shifted = [
        TempoPoint(
            Fraction(0),
            tempo_map.bpm_at(start),
            active.interpolation_to_next if active_index +
            1 < len(points) else "step",
        )
    ]
    shifted.extend(
        TempoPoint(point.at_beats - start, point.bpm,
                   point.interpolation_to_next)
        for point in points[active_index + 1:]
    )
    return TempoMap(tuple(shifted))


def render_event_window(
    events: Sequence[MusicalEvent],
    start: Fraction,
    end: Fraction,
    tempo_map: TempoMap,
    cancel_event: Any | None = None,
) -> np.ndarray:
    """Render an event window through Reawarp's canonical ScoreRenderer."""
    if cancel_event is not None and cancel_event.is_set():
        raise RuntimeError("rhythm/rupture audition cancelled")
    local_tempo = slice_tempo_map(tempo_map, start)
    local_events = tuple(
        replace(
            event,
            onset_beats=event.onset_beats - start,
            parameters={**event.parameters, **
                        VOICE_TUNING.get(event.voice_id, {})},
        )
        for event in events
        if start <= event.onset_beats < end
    )
    duration = max(0.01, local_tempo.beat_to_seconds(end - start))
    score = Score(
        title="REAWARP / RHYTHM & RUPTURE AUDITION",
        tempo_map=local_tempo,
        meter_map=MeterMap(),
        events=local_events,
        metadata={
            "sample_rate": SAMPLE_RATE,
            "duration_seconds": duration,
            "chemistry_audition": True,
        },
    )
    rendered = ScoreRenderer().render(
        score, SAMPLE_RATE, cancel_event=cancel_event
    )
    if cancel_event is not None and cancel_event.is_set():
        raise RuntimeError("rhythm/rupture audition cancelled")
    return rendered.render_master()


def apply_shared_headroom(before: np.ndarray, after: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Apply one common peak-safety gain, preserving relative before/after loudness."""
    peak_before = float(np.max(np.abs(before))) if before.size else 0.0
    peak_after = float(np.max(np.abs(after))) if after.size else 0.0
    gain = min(1.0, 0.89 / max(peak_before, peak_after, 1e-12))
    return (
        np.asarray(before * np.float32(gain), dtype=np.float32),
        np.asarray(after * np.float32(gain), dtype=np.float32),
    )


def build_reference_events(
    layers: Sequence[PolymetricLayer],
    end: Fraction,
    seed: int | str,
    max_events: int = 16_384,
) -> tuple[MusicalEvent, ...]:
    static_layers = tuple(
        replace(
            layer,
            phase_drift_per_cycle=Fraction(0),
            dropout_probability=0.0,
            ghost_probability=0.0,
            max_ghosts_per_cycle=0,
        )
        for layer in layers
    )
    return build_polymetric_weave(
        0, end, static_layers,
        seed=derive_seed(seed, "chem03:reference-groove"),
        max_events=max_events,
    ).events


class RhythmRupturePage(QWidget):
    """Editable UI for the rational phase weave and symbolic rupture grammar."""

    materialCommitRequested = Signal(dict)
    materialReviewRequested = Signal(dict)

    def __init__(self, player: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.player = player
        self._worker: CancellableRenderWorker | None = None
        self._project_score: Score | None = None
        self._last_weave_before: tuple[MusicalEvent, ...] | None = None
        self._last_weave_after: tuple[MusicalEvent, ...] | None = None
        self._weave_result: dict[str, Any] | None = None
        self._rupture_result: dict[str, Any] | None = None
        self._selected_audio: np.ndarray | None = None
        self._selected_rate = SAMPLE_RATE
        self._material_records: dict[str, dict[str, Any]] = {}
        self._material_reviews: dict[str, dict[str, Any]] = {}
        self._selected_material_id: str | None = None
        self._archive_replay: dict[str, Any] | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(9)
        title = QLabel("RHYTHM & RUPTURE / CHEM-02 · CHEM-03")
        title.setObjectName("sectionTitle")
        root.addWidget(title)
        intro = QLabel(
            "Explore exact rational cycle relationships, controlled phase drift, "
            "protected anchors and phrase-local rupture. Before/after audio uses "
            "the same ScoreRenderer and one shared headroom gain."
        )
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        root.addWidget(intro)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_weave_tab(), "POLYMETRIC PHASE WEAVE")
        self.tabs.addTab(self._build_rupture_tab(), "RUPTURE GRAMMAR")
        self.tabs.addTab(self._build_archive_tab(), "GESTURE ARCHIVE")
        root.addWidget(self.tabs, 1)

        production_group = QGroupBox(
            "PRODUCTION / MATERIALISE A SELECTED GESTURE")
        production_form = QFormLayout(production_group)
        self.material_target = QComboBox()
        self.material_target.addItem("NO ELIGIBLE PHRASES", None)
        self.material_target.setEnabled(False)
        self.material_target.currentIndexChanged.connect(
            self._refresh_material_controls
        )
        production_form.addRow("Target M28 phrase", self.material_target)

        self.material_mode = QComboBox()
        self.material_mode.addItem("REPLACE PHRASE CONTENT", "replace")
        self.material_mode.addItem("ADD AS A NEW RHYTHMIC LAYER", "layer")
        production_form.addRow("Import mode", self.material_mode)

        material_actions = QHBoxLayout()
        self.commit_weave_button = QPushButton("COMMIT SELECTED WEAVE")
        self.commit_weave_button.clicked.connect(self._commit_weave)
        self.commit_rupture_button = QPushButton("COMMIT RUPTURE")
        self.commit_rupture_button.clicked.connect(self._commit_rupture)
        material_actions.addWidget(self.commit_weave_button)
        material_actions.addWidget(self.commit_rupture_button)
        production_form.addRow(material_actions)

        self.material_status = QLabel(
            "Load a project with an editable M28 phrase plan to materialise gestures."
        )
        self.material_status.setObjectName("muted")
        self.material_status.setWordWrap(True)
        production_form.addRow(self.material_status)
        root.addWidget(production_group)

        self.status = QLabel(
            "Ready · deterministic research workspace · no source Score is modified."
        )
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        self._refresh_material_controls()

    def _build_weave_tab(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 8, 0, 0)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        settings = QWidget()
        settings.setMinimumWidth(330)
        settings.setMaximumWidth(500)
        form_layout = QVBoxLayout(settings)
        form_layout.setContentsMargins(0, 0, 4, 0)
        form_layout.setSpacing(8)

        global_group = QGroupBox("WEAVE WINDOW / REPRODUCIBILITY")
        form = QFormLayout(global_group)
        self.weave_seed = QLineEdit("4312")
        form.addRow("Root seed", self.weave_seed)
        self.weave_bars = QSpinBox()
        self.weave_bars.setRange(1, 32)
        self.weave_bars.setValue(8)
        form.addRow("Length", self.weave_bars)
        self.weave_tempo = QDoubleSpinBox()
        self.weave_tempo.setRange(40.0, 240.0)
        self.weave_tempo.setDecimals(1)
        self.weave_tempo.setSuffix(" BPM")
        self.weave_tempo.setValue(92.0)
        form.addRow("Audition tempo", self.weave_tempo)
        self.weave_budget = QSpinBox()
        self.weave_budget.setRange(128, 100_000)
        self.weave_budget.setSingleStep(512)
        self.weave_budget.setValue(16_384)
        form.addRow("Event budget", self.weave_budget)
        form_layout.addWidget(global_group)

        layer_group = QGroupBox("INDEPENDENT RHYTHMIC LAYERS")
        layer_layout = QVBoxLayout(layer_group)
        self.layer_table = QTableWidget(
            len(DEFAULT_LAYERS), len(LAYER_HEADERS))
        self.layer_table.setHorizontalHeaderLabels(list(LAYER_HEADERS))
        self.layer_table.verticalHeader().setVisible(False)
        self.layer_table.setAlternatingRowColors(True)
        self.layer_table.setMinimumHeight(180)
        self.layer_table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.layer_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        for row, values in enumerate(DEFAULT_LAYERS):
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.layer_table.setItem(row, column, item)
        layer_layout.addWidget(self.layer_table)
        layer_note = QLabel(
            "Cycle, phase and drift accept exact fractions (e.g. 7/2 or 1/8). "
            "Two active kick steps remain protected anchors."
        )
        layer_note.setObjectName("muted")
        layer_note.setWordWrap(True)
        layer_layout.addWidget(layer_note)
        form_layout.addWidget(layer_group)
        self.weave_button = QPushButton(
            "BUILD STATIC / PHASE-DRIFT COMPARISON")
        self.weave_button.setObjectName("primaryAction")
        self.weave_button.clicked.connect(self._request_weave)
        form_layout.addWidget(self.weave_button)
        form_layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(settings)
        split.addWidget(scroll)

        result = QWidget()
        result_layout = QVBoxLayout(result)
        result_layout.setContentsMargins(4, 0, 0, 0)
        self.weave_summary = QLabel(
            "NO WEAVE / Build a comparison to audition both versions.")
        self.weave_summary.setObjectName("sectionTitle")
        self.weave_summary.setWordWrap(True)
        result_layout.addWidget(self.weave_summary)
        row = QHBoxLayout()
        row.addWidget(QLabel("AUDITION"))
        self.weave_version = QComboBox()
        self.weave_version.addItem("BEFORE · STATIC CYCLES", "before")
        self.weave_version.addItem("AFTER · PHASE WEAVE", "after")
        self.weave_version.setEnabled(False)
        self.weave_version.currentIndexChanged.connect(
            self._weave_version_changed)
        row.addWidget(self.weave_version, 1)
        self.weave_play = QPushButton("PLAY")
        self.weave_play.clicked.connect(self._play_selected)
        self.weave_play.setEnabled(False)
        row.addWidget(self.weave_play)
        self.weave_stop = QPushButton("STOP")
        self.weave_stop.clicked.connect(self._stop_playback)
        self.weave_stop.setEnabled(False)
        row.addWidget(self.weave_stop)
        result_layout.addLayout(row)
        self.weave_metrics = QLabel(
            "EVENTS —  ·  ALIGNMENT —  ·  DROPS —  ·  GHOSTS —")
        self.weave_metrics.setObjectName("sectionTitle")
        self.weave_metrics.setWordWrap(True)
        result_layout.addWidget(self.weave_metrics)
        self.weave_preview = AudioPreview()
        self.weave_preview.setMinimumHeight(220)
        result_layout.addWidget(self.weave_preview, 2)
        self.weave_diagnostics = self._make_table(
            ("VOICE", "CYCLES", "BASE HITS", "WEAVE HITS", "DROPPED", "GHOSTS")
        )
        result_layout.addWidget(self.weave_diagnostics, 1)
        split.addWidget(result)
        split.setSizes([405, 790])
        layout.addWidget(split, 1)
        return page

    def _build_rupture_tab(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 8, 0, 0)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        settings = QWidget()
        settings.setMinimumWidth(315)
        settings.setMaximumWidth(440)
        form_layout = QVBoxLayout(settings)
        form_layout.setContentsMargins(0, 0, 4, 0)
        form_layout.setSpacing(8)

        source_group = QGroupBox("SOURCE PHRASE / WINDOW")
        source_form = QFormLayout(source_group)
        self.rupture_source = QComboBox()
        self.rupture_source.addItem("BUILT-IN REFERENCE GROOVE", "reference")
        self.rupture_source.currentIndexChanged.connect(self._source_changed)
        source_form.addRow("Source", self.rupture_source)
        self.rupture_start = QLineEdit("0")
        self.rupture_end = QLineEdit("16")
        source_form.addRow("Start beat", self.rupture_start)
        source_form.addRow("End beat", self.rupture_end)
        self.rupture_tempo = QDoubleSpinBox()
        self.rupture_tempo.setRange(40.0, 240.0)
        self.rupture_tempo.setDecimals(1)
        self.rupture_tempo.setSuffix(" BPM")
        self.rupture_tempo.setValue(92.0)
        source_form.addRow("Reference tempo", self.rupture_tempo)
        form_layout.addWidget(source_group)

        grammar_group = QGroupBox("RUPTURE GRAMMAR")
        grammar_form = QFormLayout(grammar_group)
        self.rupture_profile = QComboBox()
        for label, value in (
            ("SHATTER", "shatter"),
            ("BURST → GAP", "burst_gap"),
            ("STUTTER → RETURN", "stutter_return"),
            ("COLLAPSE", "collapse"),
        ):
            self.rupture_profile.addItem(label, value)
        grammar_form.addRow("Gesture", self.rupture_profile)
        self.rupture_seed = QLineEdit("4312")
        grammar_form.addRow("Root seed", self.rupture_seed)
        self.rupture_budget = QSpinBox()
        self.rupture_budget.setRange(1, 128)
        self.rupture_budget.setValue(32)
        grammar_form.addRow("Generated-event budget", self.rupture_budget)
        self.protected_ids = QLineEdit()
        self.protected_ids.setPlaceholderText(
            "Optional event IDs, comma-separated")
        grammar_form.addRow("Additional anchors", self.protected_ids)
        form_layout.addWidget(grammar_group)
        self.rupture_button = QPushButton(
            "APPLY RUPTURE / RENDER BEFORE + AFTER")
        self.rupture_button.setObjectName("primaryAction")
        self.rupture_button.clicked.connect(self._request_rupture)
        form_layout.addWidget(self.rupture_button)
        self.project_source_note = QLabel(
            "Project Score source becomes available when a composition is loaded."
        )
        self.project_source_note.setObjectName("muted")
        self.project_source_note.setWordWrap(True)
        form_layout.addWidget(self.project_source_note)
        form_layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(settings)
        split.addWidget(scroll)

        result = QWidget()
        result_layout = QVBoxLayout(result)
        result_layout.setContentsMargins(4, 0, 0, 0)
        self.rupture_summary = QLabel(
            "NO RUPTURE / Choose a source phrase and a profile to begin."
        )
        self.rupture_summary.setObjectName("sectionTitle")
        self.rupture_summary.setWordWrap(True)
        result_layout.addWidget(self.rupture_summary)
        row = QHBoxLayout()
        row.addWidget(QLabel("AUDITION"))
        self.rupture_version = QComboBox()
        self.rupture_version.addItem("BEFORE · SOURCE", "before")
        self.rupture_version.addItem("AFTER · RUPTURE", "after")
        self.rupture_version.setEnabled(False)
        self.rupture_version.currentIndexChanged.connect(
            self._rupture_version_changed)
        row.addWidget(self.rupture_version, 1)
        self.rupture_play = QPushButton("PLAY")
        self.rupture_play.clicked.connect(self._play_selected)
        self.rupture_play.setEnabled(False)
        row.addWidget(self.rupture_play)
        self.rupture_stop = QPushButton("STOP")
        self.rupture_stop.clicked.connect(self._stop_playback)
        self.rupture_stop.setEnabled(False)
        row.addWidget(self.rupture_stop)
        result_layout.addLayout(row)
        self.rupture_metrics = QLabel(
            "SOURCE —  ·  PRESERVED —  ·  OMITTED —  ·  DERIVED —")
        self.rupture_metrics.setObjectName("sectionTitle")
        self.rupture_metrics.setWordWrap(True)
        result_layout.addWidget(self.rupture_metrics)
        self.rupture_preview = AudioPreview()
        self.rupture_preview.setMinimumHeight(210)
        result_layout.addWidget(self.rupture_preview, 2)
        self.rupture_details = QLabel(
            "Recipe rationale and intentional silence windows appear here.")
        self.rupture_details.setObjectName("muted")
        self.rupture_details.setWordWrap(True)
        result_layout.addWidget(self.rupture_details)
        self.expansion_table = self._make_table(
            ("SOURCE EVENT", "OPERATION", "ONSET OFFSETS / BEATS", "VELOCITY CONTOUR")
        )
        result_layout.addWidget(self.expansion_table, 1)
        split.addWidget(result)
        split.setSizes([365, 830])
        layout.addWidget(split, 1)
        return page

    def _build_archive_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)

        self.archive_table = self._make_table(
            ("GESTURE", "TARGET PHRASE", "SEED", "MODE", "REVIEW")
        )
        self.archive_table.currentCellChanged.connect(
            self._archive_selection_changed
        )
        layout.addWidget(self.archive_table, 2)

        self.archive_details = QLabel(
            "Saved gestures are retained in the project Score."
        )
        self.archive_details.setObjectName("muted")
        self.archive_details.setWordWrap(True)
        layout.addWidget(self.archive_details)

        actions = QHBoxLayout()
        self.archive_verify_button = QPushButton("VERIFY & REPLAY")
        self.archive_verify_button.clicked.connect(
            self._verify_archive_selection)
        self.archive_version = QComboBox()
        self.archive_version.addItem("BEFORE / SOURCE", "before")
        self.archive_version.addItem("AFTER / SAVED GESTURE", "after")
        self.archive_version.setEnabled(False)
        self.archive_version.currentIndexChanged.connect(
            self._archive_version_changed
        )
        self.archive_play_button = QPushButton("PLAY")
        self.archive_play_button.clicked.connect(self._play_archive_audio)
        self.archive_stop_button = QPushButton("STOP")
        self.archive_stop_button.clicked.connect(self._stop_playback)
        self.archive_use_button = QPushButton("USE IN SELECTED PHRASE")
        self.archive_use_button.clicked.connect(self._use_archived_material)
        actions.addWidget(self.archive_verify_button)
        actions.addWidget(self.archive_version, 1)
        actions.addWidget(self.archive_play_button)
        actions.addWidget(self.archive_stop_button)
        actions.addWidget(self.archive_use_button)
        layout.addLayout(actions)

        self.archive_preview = AudioPreview()
        self.archive_preview.setMinimumHeight(180)
        layout.addWidget(self.archive_preview, 2)

        review = QGroupBox("HUMAN REVIEW / APPEND-ONLY DECISION")
        review_form = QFormLayout(review)
        self.archive_decision = QComboBox()
        for label, value in (
            ("KEEP", "keep"), ("REJECT", "reject"),
            ("REVISE", "revise"), ("DEFER", "defer"),
        ):
            self.archive_decision.addItem(label, value)
        review_form.addRow("Decision", self.archive_decision)
        self.archive_notes = QPlainTextEdit()
        self.archive_notes.setPlaceholderText(
            "What worked or failed in context? What should change next time?"
        )
        self.archive_notes.setMaximumHeight(82)
        review_form.addRow("Listening notes", self.archive_notes)
        self.archive_review_button = QPushButton("SAVE REVIEW DECISION")
        self.archive_review_button.clicked.connect(self._save_archive_review)
        review_form.addRow(self.archive_review_button)
        layout.addWidget(review, 1)
        return page

    @staticmethod
    def _make_table(headers: tuple[str, ...]) -> QTableWidget:
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(list(headers))
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        table.horizontalHeader().setStretchLastSection(True)
        return table

    def _layer_rows(self) -> tuple[dict[str, Any], ...]:
        rows = []
        for row in range(self.layer_table.rowCount()):
            values = [
                self.layer_table.item(row, column).text().strip()
                if self.layer_table.item(row, column) is not None else ""
                for column in range(self.layer_table.columnCount())
            ]
            voice = values[0]
            if not voice:
                continue
            try:
                rows.append({
                    "voice_id": voice,
                    "cycle_beats": values[1],
                    "steps_per_cycle": int(values[2]),
                    "pulses": int(values[3]),
                    "phase_beats": values[4],
                    "phase_drift_per_cycle": values[5],
                    "dropout_probability": float(values[6]),
                    "ghost_probability": float(values[7]),
                    "max_ghosts_per_cycle": int(values[8]),
                })
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"{voice}: invalid layer parameter ({exc}).") from exc
        return tuple(rows)

    def _request_weave(self) -> None:
        try:
            settings = {
                "seed": parse_seed(self.weave_seed.text()),
                "end": Fraction(int(self.weave_bars.value()) * 4),
                "bpm": float(self.weave_tempo.value()),
                "budget": int(self.weave_budget.value()),
                "layers": make_layers(self._layer_rows()),
            }
        except (ValueError, TypeError) as exc:
            self.status.setText(f"WEAVE PARAMETERS · {exc}")
            return
        self._start_job(
            "weave",
            lambda cancel: self._build_weave_comparison(settings, cancel),
        )

    @staticmethod
    def _build_weave_comparison(settings: dict[str, Any], cancel: Any) -> dict[str, Any]:
        layers = settings["layers"]
        static_layers = tuple(
            replace(
                layer,
                phase_drift_per_cycle=Fraction(0),
                dropout_probability=0.0,
                ghost_probability=0.0,
                max_ghosts_per_cycle=0,
            )
            for layer in layers
        )
        before = build_polymetric_weave(
            0, settings["end"], static_layers,
            seed=settings["seed"], max_events=settings["budget"],
        )
        if cancel.is_set():
            raise RuntimeError("phase-weave comparison cancelled")
        after = build_polymetric_weave(
            0, settings["end"], layers,
            seed=settings["seed"], max_events=settings["budget"],
        )
        tempo = TempoMap.constant(settings["bpm"])
        before_audio = render_event_window(
            before.events, Fraction(0), settings["end"], tempo, cancel
        )
        after_audio = render_event_window(
            after.events, Fraction(0), settings["end"], tempo, cancel
        )
        before_audio, after_audio = apply_shared_headroom(
            before_audio, after_audio)
        return {
            "before": before,
            "after": after,
            "before_audio": before_audio,
            "after_audio": after_audio,
            "sample_rate": SAMPLE_RATE,
            "tempo": tempo,
            "seed": settings["seed"],
            "end_beats": settings["end"],
            "layers": layers,
            "max_events": settings["budget"],
        }

    def _request_rupture(self) -> None:
        try:
            source_kind = str(self.rupture_source.currentData() or "reference")
            start = parse_fraction(self.rupture_start.text(), "Start beat")
            end = parse_fraction(self.rupture_end.text(), "End beat")
            if start < 0 or end <= start:
                raise ValueError(
                    "End beat must exceed Start beat; both must be non-negative.")
            seed = parse_seed(self.rupture_seed.text())
            layers = make_layers(self._layer_rows(), static=True)
            settings = {
                "source_kind": source_kind,
                "start": start,
                "end": end,
                "seed": seed,
                "profile": str(self.rupture_profile.currentData()),
                "budget": int(self.rupture_budget.value()),
                "protected": tuple(
                    item.strip()
                    for item in self.protected_ids.text().split(",")
                    if item.strip()
                ),
                "layers": layers,
                "project_score": self._project_score if source_kind == "project" else None,
                "latest_weave": self._last_weave_after if source_kind == "weave" else None,
                "reference_seed": (
                    self._weave_result["seed"]
                    if source_kind == "weave" and self._weave_result
                    else seed
                ),
                "tempo_map": (
                    self._project_score.tempo_map
                    if source_kind == "project" and self._project_score is not None
                    else self._weave_result["tempo"]
                    if source_kind == "weave" and self._weave_result is not None
                    else TempoMap.constant(float(self.rupture_tempo.value()))
                ),
            }
            if source_kind == "project" and settings["project_score"] is None:
                raise ValueError("No current project Score is available.")
            if source_kind == "weave" and settings["latest_weave"] is None:
                raise ValueError(
                    "Build a phase weave first, or choose another source.")
        except (ValueError, TypeError) as exc:
            self.status.setText(f"RUPTURE PARAMETERS · {exc}")
            return
        self._start_job(
            "rupture",
            lambda cancel: self._build_rupture_comparison(settings, cancel),
        )

    @staticmethod
    def _build_rupture_comparison(settings: dict[str, Any], cancel: Any) -> dict[str, Any]:
        start, end = settings["start"], settings["end"]
        source_kind = settings["source_kind"]
        project_score = settings["project_score"]
        if source_kind == "project":
            source_events = tuple(project_score.events)
        elif source_kind == "weave":
            source_events = tuple(settings["latest_weave"])
        else:
            source_events = build_reference_events(
                settings["layers"], end, settings["reference_seed"]
            )
        tempo = settings["tempo_map"]

        source_events = tuple(
            event for event in source_events
            if start <= event.onset_beats < end
            and event.kind not in {"control", "marker"}
        )
        if not source_events:
            raise ValueError(
                "The selected beat window contains no audible events. "
                "Adjust the beat range or choose another source."
            )
        if cancel.is_set():
            raise RuntimeError("rupture comparison cancelled")

        result = compose_rhythmic_rupture(
            source_events,
            start,
            end,
            profile=settings["profile"],
            seed=settings["seed"],
            protected_event_ids=settings["protected"],
            max_generated_events=settings["budget"],
        )
        before_audio = render_event_window(
            source_events, start, end, tempo, cancel)
        after_audio = render_event_window(
            result.events, start, end, tempo, cancel)
        before_audio, after_audio = apply_shared_headroom(
            before_audio, after_audio)
        return {
            "source_events": source_events,
            "result": result,
            "before_audio": before_audio,
            "after_audio": after_audio,
            "sample_rate": SAMPLE_RATE,
            "source_kind": source_kind,
        }

    def _start_job(self, kind: str, operation) -> None:
        if self._worker is not None:
            self.status.setText("A comparison is already rendering.")
            return
        self._set_busy(True)
        self.status.setText(
            "Generating exact Score events and rendering both audition versions…")
        worker = CancellableRenderWorker(operation)
        worker.signals.finished.connect(
            lambda result, job=kind: self._job_finished(job, result)
        )
        worker.signals.error.connect(
            lambda message, job=kind: self._job_failed(job, message)
        )
        self._worker = worker
        self._refresh_material_controls()
        QThreadPool.globalInstance().start(worker)

    def _set_busy(self, busy: bool) -> None:
        for control in (
            self.weave_seed, self.weave_bars, self.weave_tempo, self.weave_budget,
            self.rupture_source, self.rupture_start, self.rupture_end,
            self.rupture_tempo, self.rupture_profile, self.rupture_seed,
            self.rupture_budget, self.protected_ids, self.layer_table,
            self.material_target, self.material_mode,
            self.archive_table, self.archive_decision, self.archive_notes,
            self.archive_version, self.archive_verify_button, self.archive_play_button,
            self.archive_stop_button, self.archive_use_button,
            self.archive_review_button,
        ):
            control.setEnabled(not busy)
        self.weave_button.setEnabled(not busy)
        self.rupture_button.setEnabled(not busy)
        self._refresh_material_controls()
        self._source_changed(self.rupture_source.currentIndex())

    def _job_finished(self, kind: str, result: object) -> None:
        self._worker = None
        self._set_busy(False)
        if not isinstance(result, dict):
            self._job_failed(
                kind, "The comparison worker returned an invalid result.")
            return
        if kind == "weave":
            self._weave_result = result
            self._last_weave_before = tuple(result["before"].events)
            self._last_weave_after = tuple(result["after"].events)
            self._refresh_source_options()
            self.weave_version.setEnabled(True)
            self.weave_summary.setText(
                f"STATIC {result['before'].event_count} EVENTS  →  "
                f"PHASE WEAVE {result['after'].event_count} EVENTS  ·  "
                f"{int(self.weave_bars.value())} BARS  ·  "
                f"{float(self.weave_tempo.value()):.1f} BPM  ·  "
                f"SEED {result['seed']}"
            )
            self._populate_weave_diagnostics(result["before"], result["after"])
            self.weave_version.setCurrentIndex(1)
            self.status.setText(
                "Polymetric comparison ready · drift/dropout/ghosts are isolated from the static baseline."
            )
        elif kind == "archive":
            self._archive_replay = result
            self.archive_version.setCurrentIndex(1)
            self._archive_version_changed(self.archive_version.currentIndex())
            self.archive_details.setText(
                f"VERIFIED · {result['algorithm_id']} v{result['algorithm_version']} · "
                f"SEED {result['seed']} · {len(result['events'])} regenerated event(s)\n"
                f"TARGET {result['target_phrase_id']} · MATERIAL {result['material_id']}\n"
                "The recipe, source snapshot and generated event fingerprint match the saved record."
            )
            self.archive_preview.set_audio(
                result["after_audio"], result["sample_rate"]
            )
        elif kind == "rupture":
            self._rupture_result = result
            self.rupture_version.setEnabled(True)
            rupture: RuptureResult = result["result"]
            recipe = rupture.recipe
            self.rupture_summary.setText(
                f"{recipe.profile.replace('_', ' ').upper()}  ·  "
                f"{len(result['source_events'])} SOURCE  →  "
                f"{len(rupture.events)} AFTER  ·  "
                f"SEED {recipe.seed}  ·  {recipe.recipe_id}"
            )
            gaps = ", ".join(
                f"{left}–{right} beats" for left, right in recipe.silence_windows
            ) or "none"
            expansions = "; ".join(
                f"{item.operation}: {len(item.onset_offsets)} from {item.source_event_id}"
                for item in recipe.expansions
            ) or "no expansions"
            self.rupture_details.setText(
                f"{recipe.rationale}\n"
                f"PRESERVED {len(rupture.preserved_event_ids)}  ·  "
                f"OMITTED {len(rupture.omitted_event_ids)}  ·  "
                f"DERIVED {len(rupture.derived_event_ids)}  ·  SILENCE {gaps}\n"
                f"EXPANSIONS: {expansions}"
            )
            self._populate_expansions(recipe)
            self.rupture_version.setCurrentIndex(1)
            self.status.setText(
                "Rupture comparison ready · source events and project Score remain unchanged."
            )
        self._refresh_material_controls()

    def _job_failed(self, kind: str, message: object) -> None:
        self._worker = None
        self._set_busy(False)
        detail = str(message).split("\n\n", 1)[0]
        label = (
            "PHASE WEAVE" if kind == "weave"
            else "GESTURE ARCHIVE" if kind == "archive"
            else "RUPTURE"
        )
        self.status.setText(f"{label} COMPARISON FAILED · {detail}")
        QMessageBox.warning(self, "Rhythm & Rupture", detail)

    def _populate_weave_diagnostics(
        self,
        before: PolymetricWeaveResult,
        after: PolymetricWeaveResult,
    ) -> None:
        base = {item.voice_id: item for item in before.layer_diagnostics}
        woven = {item.voice_id: item for item in after.layer_diagnostics}
        voices = sorted(set(base) | set(woven))
        self.weave_diagnostics.setRowCount(len(voices))
        for row, voice in enumerate(voices):
            old, new = base.get(voice), woven.get(voice)
            values = (
                voice.upper(),
                str(new.cycle_count if new else old.cycle_count),
                str(old.pulse_events if old else 0),
                str(new.pulse_events if new else 0),
                str(new.dropped_pulses if new else 0),
                str(new.ghost_events if new else 0),
            )
            for column, value in enumerate(values):
                self.weave_diagnostics.setItem(
                    row, column, QTableWidgetItem(value))
        self.weave_metrics.setText(
            f"EVENTS {before.event_count} → {after.event_count}  ·  "
            f"ALIGNMENT {after.alignment_period_beats} BEATS  ·  "
            f"DROPS {after.dropped_count}  ·  GHOSTS {after.ghost_count}"
        )

    def _populate_expansions(self, recipe) -> None:
        self.expansion_table.setRowCount(len(recipe.expansions))
        for row, expansion in enumerate(recipe.expansions):
            values = (
                expansion.source_event_id,
                expansion.operation.upper(),
                ", ".join(str(value) for value in expansion.onset_offsets),
                ", ".join(
                    f"{value:.2f}" for value in expansion.velocity_scales),
            )
            for column, value in enumerate(values):
                self.expansion_table.setItem(
                    row, column, QTableWidgetItem(str(value)))

    def _weave_version_changed(self, _index: int) -> None:
        if self._weave_result is None:
            return
        key = str(self.weave_version.currentData())
        audio = self._weave_result.get(f"{key}_audio")
        if audio is None:
            return
        self._selected_audio = audio
        self._selected_rate = int(self._weave_result["sample_rate"])
        self.weave_preview.set_audio(audio, self._selected_rate)
        self.weave_play.setEnabled(True)
        result = self._weave_result[key]
        if key == "before":
            self.weave_metrics.setText(
                f"STATIC CYCLES  ·  {result.event_count} EVENTS  ·  "
                f"{len(result.layer_diagnostics)} LAYERS"
            )
        else:
            self.weave_metrics.setText(
                f"PHASE WEAVE  ·  {result.event_count} EVENTS  ·  "
                f"ALIGNMENT {result.alignment_period_beats} BEATS  ·  "
                f"{result.dropped_count} DROPS  ·  {result.ghost_count} GHOSTS"
            )

    def _rupture_version_changed(self, _index: int) -> None:
        if self._rupture_result is None:
            return
        key = str(self.rupture_version.currentData())
        audio = self._rupture_result.get(f"{key}_audio")
        if audio is None:
            return
        self._selected_audio = audio
        self._selected_rate = int(self._rupture_result["sample_rate"])
        self.rupture_preview.set_audio(audio, self._selected_rate)
        self.rupture_play.setEnabled(True)
        result: RuptureResult = self._rupture_result["result"]
        if key == "before":
            self.rupture_metrics.setText(
                f"SOURCE EVENTS {len(self._rupture_result['source_events'])}  ·  "
                f"PROFILE {result.recipe.profile.upper()}  ·  ORIGINAL"
            )
        else:
            self.rupture_metrics.setText(
                f"SOURCE {len(self._rupture_result['source_events'])}  ·  "
                f"PRESERVED {len(result.preserved_event_ids)}  ·  "
                f"OMITTED {len(result.omitted_event_ids)}  ·  "
                f"DERIVED {len(result.derived_event_ids)}"
            )

    def _play_selected(self) -> None:
        if self._selected_audio is None or not self._selected_audio.size:
            return
        try:
            self.player.start(self._selected_audio, self._selected_rate)
        except Exception as exc:
            QMessageBox.warning(self, "Audio playback", str(exc))
            self.status.setText(f"Playback unavailable · {exc}")
            return
        self.weave_stop.setEnabled(True)
        self.rupture_stop.setEnabled(True)
        self.status.setText("Playing the selected before/after comparison.")

    def _stop_playback(self) -> None:
        try:
            self.player.stop()
        except Exception:
            pass
        self.weave_stop.setEnabled(False)
        self.rupture_stop.setEnabled(False)
        self.archive_stop_button.setEnabled(False)
        self.status.setText("Audition stopped.")

    def _source_changed(self, _index: int) -> None:
        source = str(self.rupture_source.currentData() or "reference")
        using_project = source == "project" and self._project_score is not None
        self.rupture_tempo.setEnabled(
            not using_project and self.weave_button.isEnabled())
        if using_project:
            try:
                start = parse_fraction(self.rupture_start.text(), "Start beat")
            except ValueError:
                start = Fraction(0)
            self.rupture_tempo.setValue(
                float(self._project_score.tempo_map.bpm_at(start))
            )
            self.project_source_note.setText(
                f"Using current project Score · {len(self._project_score.events)} events. "
                "The source remains unchanged."
            )
        elif source == "weave":
            self.project_source_note.setText(
                "Using the most recently generated phase-weave result as the source phrase."
            )
        else:
            self.project_source_note.setText(
                "Using a deterministic static reference groove built from the editable layer table."
            )

    def _refresh_source_options(self) -> None:
        selected = self.rupture_source.currentData()
        self.rupture_source.blockSignals(True)
        self.rupture_source.clear()
        self.rupture_source.addItem("BUILT-IN REFERENCE GROOVE", "reference")
        if self._last_weave_after is not None:
            self.rupture_source.addItem("LATEST PHASE WEAVE", "weave")
        if self._project_score is not None:
            self.rupture_source.addItem("CURRENT PROJECT SCORE", "project")
        index = self.rupture_source.findData(selected)
        self.rupture_source.setCurrentIndex(index if index >= 0 else 0)
        self.rupture_source.blockSignals(False)
        self._source_changed(self.rupture_source.currentIndex())

    @staticmethod
    def _layer_recipe(layer: PolymetricLayer) -> dict[str, Any]:
        return {
            "voice_id": layer.voice_id,
            "cycle_beats": str(layer.cycle_beats),
            "steps_per_cycle": layer.steps_per_cycle,
            "pulses": layer.pulses,
            "phase_beats": str(layer.phase_beats),
            "phase_drift_per_cycle": str(layer.phase_drift_per_cycle),
            "rotation": layer.rotation,
            "duration_beats": str(layer.duration_beats),
            "velocity": layer.velocity,
            "accent_step_indices": list(layer.accent_step_indices),
            "protected_step_indices": list(layer.protected_step_indices),
            "accent_boost": layer.accent_boost,
            "velocity_jitter": layer.velocity_jitter,
            "dropout_probability": layer.dropout_probability,
            "ghost_probability": layer.ghost_probability,
            "ghost_velocity_scale": layer.ghost_velocity_scale,
            "max_ghosts_per_cycle": layer.max_ghosts_per_cycle,
        }

    def _refresh_material_targets(self) -> None:
        self.material_target.blockSignals(True)
        self.material_target.clear()
        eligible = []
        score = self._project_score
        if score is not None:
            try:
                phrase_plan = PhrasePlan.from_score(score)
            except ValueError:
                phrase_plan = PhrasePlan(())
            frozen = set()
            freeze_records = score.metadata.get("m28_phrase_freezes", {})
            if isinstance(freeze_records, dict):
                frozen.update(str(item) for item in freeze_records)
            try:
                arrangement = ArrangementPlan.from_score(score)
                frozen.update(
                    item.phrase_id for item in arrangement.clips if item.frozen
                )
            except ValueError:
                pass
            for phrase in phrase_plan.phrases:
                if phrase.phrase_id in frozen:
                    continue
                label = (
                    f"{phrase.phrase_id}  ·  {phrase.start_beats}–"
                    f"{phrase.end_beats}  ·  {phrase.function.upper()}"
                )
                eligible.append((label, phrase.phrase_id))

        for label, phrase_id in eligible:
            self.material_target.addItem(label, phrase_id)
        if not eligible:
            self.material_target.addItem("NO EDITABLE M28 PHRASES", None)
            self.material_status.setText(
                "Define a phrase in Phrase Workbench, or unfreeze/branch an existing phrase, "
                "before committing experimental material."
            )
        else:
            self.material_status.setText(
                f"{len(eligible)} editable phrase(s) available · commits use exact rational beat mapping."
            )
        self.material_target.blockSignals(False)
        self.material_target.setEnabled(bool(eligible))
        self._refresh_material_controls()

    def _refresh_material_controls(self, *_args) -> None:
        idle = self._worker is None
        has_target = self.material_target.currentData() is not None
        idle_with_target = has_target and idle
        has_archive = bool(
            self._selected_material_id and self._selected_material_id in self._material_records)
        self.material_target.setEnabled(idle_with_target)
        self.material_mode.setEnabled(idle_with_target)
        self.commit_weave_button.setEnabled(
            idle_with_target and self._weave_result is not None)
        self.commit_rupture_button.setEnabled(
            idle_with_target and self._rupture_result is not None)
        self.archive_table.setEnabled(idle)
        self.archive_verify_button.setEnabled(
            idle and has_archive and self._project_score is not None)
        self.archive_use_button.setEnabled(
            idle_with_target and self._archive_replay is not None)
        self.archive_review_button.setEnabled(idle and has_archive)
        self.archive_decision.setEnabled(idle and has_archive)
        self.archive_notes.setEnabled(idle and has_archive)
        self.archive_version.setEnabled(
            idle and self._archive_replay is not None)
        self.archive_play_button.setEnabled(
            idle and self._archive_replay is not None)

    def set_commit_status(self, message: str) -> None:
        self.material_status.setText(str(message))

    def _commit_weave(self) -> None:
        if self._weave_result is None or self.material_target.currentData() is None:
            return
        variant = str(self.weave_version.currentData() or "after")
        selected = self._weave_result[variant]
        recipe = {
            "format": "eli_lab_reawarp_polymetric_weave_recipe",
            "algorithm_id": POLYMETRIC_ALGORITHM_ID,
            "algorithm_version": POLYMETRIC_ALGORITHM_VERSION,
            "seed": self._weave_result["seed"],
            "variant": variant,
            "start_beats": str(selected.start_beats),
            "end_beats": str(selected.end_beats),
            "max_events": int(self._weave_result["max_events"]),
            "layers": [
                self._layer_recipe(layer)
                for layer in self._weave_result["layers"]
            ],
        }
        self.materialCommitRequested.emit(
            {
                "phrase_id": str(self.material_target.currentData()),
                "mode": str(self.material_mode.currentData()),
                "events": tuple(selected.events),
                "source_start_beats": selected.start_beats,
                "source_end_beats": selected.end_beats,
                "algorithm_id": POLYMETRIC_ALGORITHM_ID,
                "algorithm_version": POLYMETRIC_ALGORITHM_VERSION,
                "seed": self._weave_result["seed"],
                "recipe": recipe,
                "source_snapshot_events": (),
                "label": f"{variant} polymetric weave",
            }
        )
        self.material_status.setText(
            "Polymetric gesture submitted for explicit production commit…"
        )

    def _commit_rupture(self) -> None:
        if self._rupture_result is None or self.material_target.currentData() is None:
            return
        rupture: RuptureResult = self._rupture_result["result"]
        recipe = rupture.recipe
        self.materialCommitRequested.emit(
            {
                "phrase_id": str(self.material_target.currentData()),
                "mode": str(self.material_mode.currentData()),
                "events": tuple(rupture.events),
                "source_start_beats": recipe.start_beats,
                "source_end_beats": recipe.end_beats,
                "algorithm_id": RUPTURE_ALGORITHM_ID,
                "algorithm_version": RUPTURE_ALGORITHM_VERSION,
                "seed": recipe.seed,
                "recipe": {
                    "rupture_recipe": recipe.to_dict(),
                    "source_kind": self._rupture_result["source_kind"],
                },
                "source_snapshot_events": tuple(
                    self._rupture_result["source_events"]
                ),
                "label": f"{recipe.profile} rupture",
            }
        )
        self.material_status.setText(
            "Rupture gesture submitted for explicit production commit…"
        )

    def _refresh_material_archive(self) -> None:
        previous = self._selected_material_id
        self._material_records = {}
        self._material_reviews = {}
        if self._project_score is not None:
            try:
                records = list_experimental_materials(self._project_score)
                reviews = list_experimental_material_reviews(
                    self._project_score)
            except (TypeError, ValueError) as exc:
                self.archive_table.setRowCount(0)
                self.archive_details.setText(f"ARCHIVE UNAVAILABLE · {exc}")
                self._refresh_material_controls()
                return
            self._material_records = {
                item["material_id"]: item for item in records}
            for review in reviews:
                self._material_reviews[review["material_id"]] = review

        self.archive_table.blockSignals(True)
        self.archive_table.setRowCount(0)
        selected_row = -1
        for row, record in enumerate(self._material_records.values()):
            self.archive_table.insertRow(row)
            algorithm = str(record["algorithm_id"])
            label = (
                "POLYMETRIC WEAVE" if algorithm == "polymetric_phase_weave"
                else str(record.get("recipe", {}).get("rupture_recipe", {}).get("profile", "RUPTURE")).upper()
            )
            latest = self._material_reviews.get(record["material_id"])
            values = (
                label,
                str(record.get("target_phrase_id", "")),
                str(record.get("seed", "")),
                str(record.get("mode", "")).upper(),
                str(latest.get("decision", "UNREVIEWED")
                    ).upper() if latest else "UNREVIEWED",
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole,
                                 record["material_id"])
                self.archive_table.setItem(row, column, item)
            if record["material_id"] == previous:
                selected_row = row

        if selected_row < 0 and self.archive_table.rowCount():
            selected_row = 0
        self.archive_table.blockSignals(False)
        self._selected_material_id = None
        if selected_row >= 0:
            self.archive_table.setCurrentCell(selected_row, 0)
            self._archive_selection_changed(selected_row, 0, -1, -1)
        else:
            self._archive_replay = None
            self.archive_preview.set_audio(None, SAMPLE_RATE)
            self.archive_details.setText(
                "No saved gestures yet. Materialised gestures are stored in the project Score.")
        self._refresh_material_controls()

    def _archive_selection_changed(
        self, row: int, _column: int, _previous_row: int, _previous_column: int
    ) -> None:
        item = self.archive_table.item(row, 0) if row >= 0 else None
        identifier = str(item.data(Qt.ItemDataRole.UserRole)) if item else None
        if identifier != self._selected_material_id:
            self._archive_replay = None
            self.archive_preview.set_audio(None, SAMPLE_RATE)
        self._selected_material_id = identifier
        record = self._material_records.get(identifier or "")
        if record is None:
            self.archive_details.setText(
                "Select a saved gesture to inspect its recipe.")
            self.archive_notes.clear()
            self._refresh_material_controls()
            return
        latest = self._material_reviews.get(identifier)
        self.archive_details.setText(
            f"{record['algorithm_id']} v{record['algorithm_version']} · "
            f"SEED {record['seed']} · TARGET {record['target_phrase_id']} · "
            f"{record['source_window']['start_beats']}–{record['source_window']['end_beats']} beats\n"
            f"MATERIAL {identifier} · {len(record.get('material_event_ids', []))} applied event(s) · "
            f"{record.get('mode', '').upper()} · SCHEMA {record.get('schema_version', 1)}\n"
            + (f"LATEST REVIEW {latest['decision'].upper()} · {latest.get('notes', '')}"
               if latest else "NOT YET REVIEWED")
        )
        if latest:
            index = self.archive_decision.findData(latest["decision"])
            if index >= 0:
                self.archive_decision.setCurrentIndex(index)
            self.archive_notes.setPlainText(latest.get("notes", ""))
        else:
            self.archive_decision.setCurrentIndex(0)
            self.archive_notes.clear()
        self._refresh_material_controls()

    def _verify_archive_selection(self) -> None:
        if self._project_score is None or not self._selected_material_id:
            return
        score = self._project_score
        identifier = self._selected_material_id
        self._start_job(
            "archive",
            lambda cancel: self._build_archive_replay(
                score, identifier, cancel),
        )

    @staticmethod
    def _build_archive_replay(score: Score, material_id: str, cancel: Any) -> dict[str, Any]:
        if cancel.is_set():
            raise RuntimeError("gesture archive replay cancelled")
        replay = replay_experimental_material(score, material_id)
        if cancel.is_set():
            raise RuntimeError("gesture archive replay cancelled")
        before_audio = render_event_window(
            replay.before_events,
            replay.source_start_beats,
            replay.source_end_beats,
            score.tempo_map,
            cancel,
        )
        after_audio = render_event_window(
            replay.after_events,
            replay.source_start_beats,
            replay.source_end_beats,
            score.tempo_map,
            cancel,
        )
        before_audio, after_audio = apply_shared_headroom(
            before_audio, after_audio)
        return {
            "material_id": replay.material_id,
            "algorithm_id": replay.algorithm_id,
            "algorithm_version": replay.algorithm_version,
            "seed": replay.seed,
            "target_phrase_id": replay.target_phrase_id,
            "events": replay.selected_events,
            "replay": replay,
            "before_audio": before_audio,
            "after_audio": after_audio,
            "sample_rate": SAMPLE_RATE,
        }

    def _archive_version_changed(self, _index: int) -> None:
        if self._archive_replay is None:
            return
        key = str(self.archive_version.currentData())
        audio = self._archive_replay[
            "before_audio" if key == "before" else "after_audio"
        ]
        self.archive_preview.set_audio(
            audio, self._archive_replay["sample_rate"])
        self.archive_play_button.setEnabled(bool(audio.size))

    def _play_archive_audio(self) -> None:
        if self._archive_replay is None:
            return
        key = str(self.archive_version.currentData())
        audio = self._archive_replay[
            "before_audio" if key == "before" else "after_audio"
        ]
        try:
            self.player.start(audio, self._archive_replay["sample_rate"])
        except Exception as exc:
            QMessageBox.warning(self, "Gesture archive playback", str(exc))
            self.set_archive_status(f"Playback unavailable · {exc}")
            return
        self.archive_stop_button.setEnabled(True)

    def _use_archived_material(self) -> None:
        if self._archive_replay is None or self.material_target.currentData() is None:
            return
        replay = self._archive_replay["replay"]
        recipe = dict(replay.recipe)
        recipe["reused_from_material_id"] = replay.material_id
        self.materialCommitRequested.emit(
            {
                "phrase_id": str(self.material_target.currentData()),
                "mode": str(self.material_mode.currentData()),
                "events": replay.selected_events,
                "source_start_beats": replay.source_start_beats,
                "source_end_beats": replay.source_end_beats,
                "algorithm_id": replay.algorithm_id,
                "algorithm_version": replay.algorithm_version,
                "seed": replay.seed,
                "recipe": recipe,
                "source_snapshot_events": replay.source_events,
                "label": f"replayed {replay.algorithm_id}",
            }
        )
        self.set_archive_status(
            f"Verified gesture {replay.material_id} submitted for reuse in {self.material_target.currentData()}."
        )

    def _save_archive_review(self) -> None:
        if not self._selected_material_id:
            return
        self.materialReviewRequested.emit(
            {
                "material_id": self._selected_material_id,
                "decision": str(self.archive_decision.currentData()),
                "notes": self.archive_notes.toPlainText(),
            }
        )
        self.set_archive_status("Saving human review decision…")

    def set_archive_status(self, message: str) -> None:
        self.archive_details.setText(
            (self.archive_details.text() + "\n" + str(message)).strip())

    def set_project_score(self, score: Score | None) -> None:
        """Offer the current project's immutable Score as a rupture source."""
        self._project_score = score
        self._refresh_source_options()
        self._refresh_material_targets()
        self._refresh_material_archive()

    def closeEvent(self, event) -> None:
        if self._worker is not None:
            self._worker.cancel()
        super().closeEvent(event)
