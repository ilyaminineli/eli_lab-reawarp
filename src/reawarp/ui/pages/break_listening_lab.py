"""Qt source-break listening workspace for CHEM-03.

This is a thin presentation layer over the existing deterministic listening-lab
service. It does not own a second fragment model, renderer or candidate format.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from PySide6.QtCore import Qt, QThreadPool, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
    QSpinBox, QSplitter, QTabWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from reawarp.composition.break_lab import run_source_break_listening_lab
from reawarp.export.wav import read_wav
from reawarp.samples.catalog import discover_bundled_breaks
from reawarp.ui.widgets.audio_preview import AudioPreview
from reawarp.ui.workers import RenderWorker


class BreakListeningLabPage(QWidget):
    """Render, audition and review a level-matched source-break listening set."""

    def __init__(self, player: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.player = player
        self._source_path: Path | None = None
        self._source_catalog: dict[str, Any] | None = None
        self._output_path_is_default = True
        self._source_audio: Any | None = None
        self._source_sample_rate = 48_000
        self._worker: RenderWorker | None = None
        self._result: dict[str, Any] | None = None
        self._manifest: dict[str, Any] = {}
        self._selected_track: dict[str, Any] | None = None
        self._current_audio = None
        self._current_sample_rate = 48_000
        self._reviews: dict[str, dict[str, Any]] = {}
        self._loading_review = False

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)
        title = QLabel("SOURCE BREAK LISTENING LAB / CHEM-03")
        title.setObjectName("sectionTitle")
        root.addWidget(title)
        intro = QLabel(
            "One source break, six matched listens. Compare four fragment gestures "
            "with a controlled equal-power handoff, then record what works by ear."
        )
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        root.addWidget(intro)

        body = QSplitter(Qt.Orientation.Horizontal)
        body.setChildrenCollapsible(False)
        settings = QWidget()
        settings.setMinimumWidth(270)
        settings.setMaximumWidth(390)
        settings_layout = QVBoxLayout(settings)
        settings_layout.setContentsMargins(0, 0, 4, 0)
        settings_layout.setSpacing(9)

        source_group = QGroupBox("SOURCE MATERIAL")
        source_layout = QVBoxLayout(source_group)
        source_layout.addWidget(QLabel("BUILT-IN BREAK COLLECTION"))
        self.bundled_source = QComboBox()
        self.bundled_source.addItem("SELECT A PRE-RECORDED BREAK…", None)
        self._bundled_breaks = discover_bundled_breaks()
        self._bundled_break_by_path = {
            str(item.path): item for item in self._bundled_breaks
        }
        for item in self._bundled_breaks:
            self.bundled_source.addItem(item.label, str(item.path))
        self.bundled_source.currentIndexChanged.connect(
            self._select_bundled_source
        )
        source_layout.addWidget(self.bundled_source)
        family_names = sorted(
            {item.family for item in self._bundled_breaks},
            key=str.casefold,
        )
        if self._bundled_breaks:
            collection_text = (
                f"{len(self._bundled_breaks)} pre-recorded WAVs · "
                f"{len(family_names)} families · " + ", ".join(family_names)
            )
        else:
            collection_text = "No bundled breaks found · import a PCM WAV file"
        self.bundled_collection_summary = QLabel(collection_text)
        self.bundled_collection_summary.setObjectName("muted")
        self.bundled_collection_summary.setWordWrap(True)
        source_layout.addWidget(self.bundled_collection_summary)
        self.source_path = QLineEdit()
        self.source_path.setReadOnly(True)
        self.source_path.setPlaceholderText(
            "Choose a bundled or external PCM WAV break…"
        )
        source_layout.addWidget(self.source_path)
        source_row = QHBoxLayout()
        self.choose_source_button = QPushButton("IMPORT WAV…")
        self.choose_source_button.clicked.connect(self._choose_source)
        source_row.addWidget(self.choose_source_button)
        source_note = QLabel("External PCM WAV · mono or stereo")
        source_note.setObjectName("muted")
        source_row.addWidget(source_note, 1)
        source_layout.addLayout(source_row)
        settings_layout.addWidget(source_group)

        output_group = QGroupBox("EXPERIMENT OUTPUT")
        output_form = QFormLayout(output_group)
        output_row = QHBoxLayout()
        self.output_path = QLineEdit(str(Path.cwd() / "output" / "break-lab"))
        self.output_path.textEdited.connect(self._mark_output_path_custom)
        output_row.addWidget(self.output_path, 1)
        self.choose_output_button = QPushButton("…")
        self.choose_output_button.setMaximumWidth(42)
        self.choose_output_button.setToolTip("Choose the output folder")
        self.choose_output_button.clicked.connect(self._choose_output)
        output_row.addWidget(self.choose_output_button)
        output_form.addRow("Folder", output_row)
        self.seed = QLineEdit("4312")
        self.seed.setPlaceholderText("Integer or text seed")
        output_form.addRow("Root seed", self.seed)
        self.bit_depth = QComboBox()
        self.bit_depth.addItem("24-bit PCM", 24)
        self.bit_depth.addItem("16-bit PCM", 16)
        output_form.addRow("Export format", self.bit_depth)
        settings_layout.addWidget(output_group)

        analysis_group = QGroupBox("FRAGMENT ANALYSIS")
        analysis_form = QFormLayout(analysis_group)
        self.threshold = QDoubleSpinBox()
        self.threshold.setRange(0.01, 1.0)
        self.threshold.setDecimals(2)
        self.threshold.setSingleStep(0.01)
        self.threshold.setValue(0.18)
        self.threshold.setToolTip("Lower values may detect softer attacks.")
        analysis_form.addRow("Transient threshold", self.threshold)
        self.min_interval = QDoubleSpinBox()
        self.min_interval.setRange(0.0, 250.0)
        self.min_interval.setDecimals(1)
        self.min_interval.setSuffix(" ms")
        self.min_interval.setValue(28.0)
        analysis_form.addRow("Minimum spacing", self.min_interval)
        self.max_fragments = QSpinBox()
        self.max_fragments.setRange(4, 128)
        self.max_fragments.setValue(64)
        analysis_form.addRow("Fragment limit", self.max_fragments)
        self.gap_ms = QDoubleSpinBox()
        self.gap_ms.setRange(0.0, 150.0)
        self.gap_ms.setDecimals(1)
        self.gap_ms.setSuffix(" ms")
        self.gap_ms.setValue(22.0)
        analysis_form.addRow("Rupture gap", self.gap_ms)
        self.stutter_repeats = QSpinBox()
        self.stutter_repeats.setRange(2, 8)
        self.stutter_repeats.setValue(4)
        analysis_form.addRow("Stutter repetitions", self.stutter_repeats)
        self.handoff_crossfade = QDoubleSpinBox()
        self.handoff_crossfade.setRange(0.0, 80.0)
        self.handoff_crossfade.setDecimals(1)
        self.handoff_crossfade.setSuffix(" ms")
        self.handoff_crossfade.setValue(8.0)
        self.handoff_crossfade.setToolTip(
            "Equal-power overlap used only by the fifth, controlled cutup comparison. "
            "Set to zero to disable the overlap."
        )
        analysis_form.addRow("Cutup handoff", self.handoff_crossfade)
        settings_layout.addWidget(analysis_group)

        level_group = QGroupBox("MATCHING / HEADROOM")
        level_form = QFormLayout(level_group)
        self.peak_ceiling = QDoubleSpinBox()
        self.peak_ceiling.setRange(-12.0, 0.0)
        self.peak_ceiling.setDecimals(1)
        self.peak_ceiling.setSuffix(" dBFS")
        self.peak_ceiling.setValue(-1.0)
        level_form.addRow("Peak ceiling", self.peak_ceiling)
        self.max_makeup_gain = QDoubleSpinBox()
        self.max_makeup_gain.setRange(0.0, 24.0)
        self.max_makeup_gain.setDecimals(1)
        self.max_makeup_gain.setSuffix(" dB")
        self.max_makeup_gain.setValue(12.0)
        level_form.addRow("Makeup gain cap", self.max_makeup_gain)
        self.gate_db = QDoubleSpinBox()
        self.gate_db.setRange(-90.0, -12.0)
        self.gate_db.setDecimals(1)
        self.gate_db.setSuffix(" dB")
        self.gate_db.setValue(-48.0)
        level_form.addRow("Active-frame gate", self.gate_db)
        settings_layout.addWidget(level_group)

        self.render_button = QPushButton("RENDER FIVE-WAY LISTENING SET")
        self.render_button.setObjectName("primaryAction")
        self.render_button.clicked.connect(self._render_listening_set)
        settings_layout.addWidget(self.render_button)
        self.open_report_button = QPushButton("OPEN HTML REPORT")
        self.open_report_button.clicked.connect(self._open_report)
        self.open_report_button.setEnabled(False)
        settings_layout.addWidget(self.open_report_button)
        self.open_folder_button = QPushButton("OPEN OUTPUT FOLDER")
        self.open_folder_button.clicked.connect(self._open_output_folder)
        self.open_folder_button.setEnabled(False)
        settings_layout.addWidget(self.open_folder_button)
        settings_layout.addStretch(1)
        self.status = QLabel(
            "Choose a PCM WAV break. The original source is never modified."
        )
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        settings_layout.addWidget(self.status)

        settings_scroll = QScrollArea()
        settings_scroll.setWidgetResizable(True)
        settings_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        settings_scroll.setWidget(settings)
        body.addWidget(settings_scroll)

        results = QWidget()
        results_layout = QVBoxLayout(results)
        results_layout.setContentsMargins(4, 0, 0, 0)
        results_layout.setSpacing(8)
        self.summary = QLabel("NO LISTENING SET / Render a source to compare.")
        self.summary.setObjectName("sectionTitle")
        self.summary.setWordWrap(True)
        results_layout.addWidget(self.summary)

        comparison = QSplitter(Qt.Orientation.Horizontal)
        comparison.setChildrenCollapsible(False)
        track_panel = QWidget()
        track_layout = QVBoxLayout(track_panel)
        track_layout.setContentsMargins(0, 0, 0, 0)
        track_layout.addWidget(QLabel("FIVE-WAY COMPARISON"))
        self.track_list = QListWidget()
        self.track_list.setMinimumWidth(175)
        self.track_list.currentRowChanged.connect(self._track_selected)
        track_layout.addWidget(self.track_list, 1)
        self.play_button = QPushButton("PLAY SELECTED")
        self.play_button.clicked.connect(self._play_selected)
        self.play_button.setEnabled(False)
        track_layout.addWidget(self.play_button)
        self.stop_button = QPushButton("STOP")
        self.stop_button.clicked.connect(self._stop_playback)
        self.stop_button.setEnabled(False)
        track_layout.addWidget(self.stop_button)
        comparison.addWidget(track_panel)

        detail_panel = QWidget()
        detail_layout = QVBoxLayout(detail_panel)
        detail_layout.setContentsMargins(0, 0, 0, 0)
        self.track_description = QLabel(
            "Select a render to inspect its waveform and source-frame lineage."
        )
        self.track_description.setObjectName("muted")
        self.track_description.setWordWrap(True)
        detail_layout.addWidget(self.track_description)
        self.metrics = QLabel("ACTIVE RMS —  ·  PEAK —  ·  RMS DELTA —")
        self.metrics.setObjectName("sectionTitle")
        self.metrics.setWordWrap(True)
        detail_layout.addWidget(self.metrics)
        self.preview = AudioPreview()
        self.preview.setMinimumHeight(220)
        detail_layout.addWidget(self.preview, 2)

        self.detail_tabs = QTabWidget()
        self.lineage_table = self._make_table(
            ("ID", "SOURCE FRAMES", "OUTPUT FRAMES", "GESTURE", "ANCESTRY")
        )
        self.fragment_table = self._make_table(
            ("FRAGMENT", "SOURCE FRAMES", "DURATION", "RMS", "CREST", "SPLIT")
        )
        self.detail_tabs.addTab(self.lineage_table, "PLACEMENT LINEAGE")
        self.detail_tabs.addTab(self.fragment_table, "SOURCE FRAGMENTS")
        self.lineage_table.itemSelectionChanged.connect(
            self._lineage_selection_changed
        )
        detail_layout.addWidget(self.detail_tabs, 1)

        audition_group = QGroupBox("FRAGMENT A/B AUDITION")
        audition_layout = QVBoxLayout(audition_group)
        audition_note = QLabel(
            "Select a placement above. A plays the level-matched source-reference interval; "
            "B plays the corresponding reassembled output placement."
        )
        audition_note.setObjectName("muted")
        audition_note.setWordWrap(True)
        audition_layout.addWidget(audition_note)
        audition_buttons = QHBoxLayout()
        self.play_source_fragment_button = QPushButton("PLAY A · SOURCE REF")
        self.play_source_fragment_button.clicked.connect(
            self._play_source_fragment
        )
        self.play_source_fragment_button.setEnabled(False)
        audition_buttons.addWidget(self.play_source_fragment_button)
        self.play_output_fragment_button = QPushButton("PLAY B · OUTPUT")
        self.play_output_fragment_button.clicked.connect(
            self._play_output_fragment
        )
        self.play_output_fragment_button.setEnabled(False)
        audition_buttons.addWidget(self.play_output_fragment_button)
        self.play_ab_pair_button = QPushButton("PLAY A → B")
        self.play_ab_pair_button.clicked.connect(self._play_ab_pair)
        self.play_ab_pair_button.setEnabled(False)
        audition_buttons.addWidget(self.play_ab_pair_button)
        audition_layout.addLayout(audition_buttons)
        self.repeat_audition = QCheckBox("Repeat audition 4×")
        self.repeat_audition.setToolTip(
            "Repeat the selected fragment, or the A → B pair, four times."
        )
        audition_layout.addWidget(self.repeat_audition)
        detail_layout.addWidget(audition_group)
        comparison.addWidget(detail_panel)
        comparison.setSizes([190, 760])
        results_layout.addWidget(comparison, 1)

        review_group = QGroupBox("LISTENING REVIEW / HUMAN JUDGEMENT")
        review_layout = QVBoxLayout(review_group)
        review_row = QHBoxLayout()
        self.rating = QComboBox()
        self.rating.addItem("NOT RATED", 0)
        for score, label in enumerate(
            ("WEAK", "UNCLEAR", "INTERESTING", "USEFUL", "COMPELLING"), start=1
        ):
            self.rating.addItem(f"{score} · {label}", score)
        review_row.addWidget(QLabel("Musical usefulness"))
        review_row.addWidget(self.rating, 1)
        self.save_review_button = QPushButton("SAVE REVIEW JSON")
        self.save_review_button.clicked.connect(self._save_review)
        self.save_review_button.setEnabled(False)
        review_row.addWidget(self.save_review_button)
        review_layout.addLayout(review_row)
        self.review_notes = QPlainTextEdit()
        self.review_notes.setPlaceholderText(
            "Does the source remain recognisable? Does the rupture feel intentional? "
            "Is the return musically useful, or merely more activity?"
        )
        self.review_notes.setMaximumBlockCount(200)
        self.review_notes.setFixedHeight(72)
        review_layout.addWidget(self.review_notes)
        results_layout.addWidget(review_group)

        body.addWidget(results)
        body.setStretchFactor(0, 0)
        body.setStretchFactor(1, 1)
        body.setSizes([330, 980])
        root.addWidget(body, 1)
        if self.bundled_source.count() > 1:
            self.bundled_source.setCurrentIndex(1)
        self._set_busy(False)
        self._update_source_state()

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

    @staticmethod
    def _parse_seed(value: str) -> int | str:
        text = value.strip()
        if not text:
            raise ValueError("Enter a reproducible root seed.")
        return int(text) if text.lstrip("-+").isdigit() else text

    def _choose_source(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose source break", str(Path.cwd()),
            "PCM WAV files (*.wav);;All files (*.*)"
        )
        if not path:
            return
        self.bundled_source.blockSignals(True)
        self.bundled_source.setCurrentIndex(0)
        self.bundled_source.blockSignals(False)
        self._activate_source(Path(path))

    def _select_bundled_source(self, index: int) -> None:
        value = self.bundled_source.itemData(index)
        if not value:
            return
        item = self._bundled_break_by_path.get(str(value))
        if item is None:
            self.status.setText(
                "The selected bundled break is no longer available.")
            return
        self._activate_source(
            item.path,
            source_catalog=item.catalog_metadata(),
        )

    def _activate_source(
        self,
        path: str | Path,
        *,
        source_catalog: dict[str, Any] | None = None,
    ) -> None:
        source_path = Path(path).expanduser().resolve()
        if not source_path.is_file():
            self.status.setText(f"Source WAV does not exist · {source_path}")
            self._source_path = None
            self._source_catalog = None
            self._update_source_state()
            return
        self._stop_playback()
        self._source_path = source_path
        self._source_catalog = dict(source_catalog) if source_catalog else None
        self._source_audio = None
        self._result = None
        self._manifest = {}
        self._selected_track = None
        self._current_audio = None
        self.track_list.clear()
        self.lineage_table.setRowCount(0)
        self.fragment_table.setRowCount(0)
        self.preview.set_audio(None)
        self.open_report_button.setEnabled(False)
        self.open_folder_button.setEnabled(False)
        self.save_review_button.setEnabled(False)
        self._update_fragment_audition_state()
        self.source_path.setText(str(self._source_path))
        if self._output_path_is_default:
            self.output_path.setText(
                str(Path.cwd() / "output" / "break-lab" / self._source_path.stem)
            )
        if self._source_catalog:
            family = str(self._source_catalog.get("family", "unknown"))
            variant = self._source_catalog.get("variant")
            number = f" / {int(variant):02d}" if variant is not None else ""
            self.status.setText(
                f"Built-in break loaded · {family}{number} · {self._source_path.name}"
            )
        else:
            self.status.setText(
                f"External source loaded · {self._source_path.name}")
        self._update_source_state()

    def _mark_output_path_custom(self, _text: str) -> None:
        self._output_path_is_default = False

    def _choose_output(self) -> None:
        current = self.output_path.text().strip() or str(Path.cwd())
        path = QFileDialog.getExistingDirectory(
            self, "Choose listening-lab output folder", current
        )
        if path:
            self._output_path_is_default = False
            self.output_path.setText(path)

    def _update_source_state(self) -> None:
        valid = self._source_path is not None and self._source_path.is_file()
        self.render_button.setEnabled(valid and self._worker is None)

    def _set_busy(self, busy: bool) -> None:
        for control in (
            self.bundled_source, self.choose_source_button,
            self.choose_output_button, self.output_path, self.seed,
            self.bit_depth, self.threshold,
            self.min_interval, self.max_fragments, self.gap_ms,
            self.stutter_repeats, self.handoff_crossfade,
            self.peak_ceiling, self.max_makeup_gain,
            self.gate_db,
        ):
            control.setEnabled(not busy)
        self.render_button.setEnabled(
            not busy and self._source_path is not None
            and self._source_path.is_file()
        )

    def _render_listening_set(self) -> None:
        if self._source_path is None or not self._source_path.is_file():
            self.status.setText("Choose an existing PCM WAV source first.")
            return
        if self._source_path.suffix.lower() != ".wav":
            self.status.setText(
                "The current research renderer accepts PCM WAV only.")
            return
        output_text = self.output_path.text().strip()
        if not output_text:
            self.status.setText("Choose an output folder.")
            return
        try:
            seed = self._parse_seed(self.seed.text())
            output_dir = Path(output_text).expanduser()
        except (ValueError, OSError) as exc:
            self.status.setText(str(exc))
            return

        parameters = {
            "seed": seed,
            "threshold": float(self.threshold.value()),
            "min_interval_ms": float(self.min_interval.value()),
            "max_fragments": int(self.max_fragments.value()),
            "gap_ms": float(self.gap_ms.value()),
            "stutter_repeats": int(self.stutter_repeats.value()),
            "handoff_crossfade_ms": float(self.handoff_crossfade.value()),
            "peak_ceiling_dbfs": float(self.peak_ceiling.value()),
            "max_makeup_gain_db": float(self.max_makeup_gain.value()),
            "gate_db": float(self.gate_db.value()),
            "bit_depth": int(self.bit_depth.currentData()),
            "source_catalog": (
                dict(self._source_catalog) if self._source_catalog else None
            ),
        }
        source_path = self._source_path
        self._set_busy(True)
        self.status.setText(
            "Rendering the source, four gestures and the handoff comparison…")
        worker = RenderWorker(
            lambda: run_source_break_listening_lab(
                source_path, output_dir, **parameters
            )
        )
        worker.signals.finished.connect(self._render_finished)
        worker.signals.error.connect(self._render_failed)
        self._worker = worker
        QThreadPool.globalInstance().start(worker)

    def _render_finished(self, result: object) -> None:
        self._worker = None
        self._set_busy(False)
        if not isinstance(result, dict):
            self._render_failed(
                "The listening service returned an invalid result.")
            return
        try:
            manifest = json.loads(
                Path(result["manifest_path"]).read_text(encoding="utf-8")
            )
            tracks = list(result.get("tracks", ()))
            if len(tracks) != 6:
                raise ValueError(
                    "Expected the source plus five reassembly renders.")
        except (KeyError, OSError, json.JSONDecodeError, ValueError) as exc:
            self._render_failed(f"Listening set was incomplete: {exc}")
            return

        try:
            output_dir = Path(result["output_dir"])
            source_reference = next(
                track for track in tracks
                if track.get("mode") == "source_reference"
            )
            source_reference_path = output_dir / \
                str(source_reference["filename"])
            source_audio, source_sample_rate = read_wav(source_reference_path)
            expected_sample_rate = int(manifest.get(
                "source", {}).get("sample_rate", 0))
            expected_frames = int(manifest.get(
                "source", {}).get("frame_count", 0))
            if source_sample_rate != expected_sample_rate:
                raise ValueError(
                    "Source-reference sample rate does not match the manifest.")
            if len(source_audio) != expected_frames:
                raise ValueError(
                    "Source-reference frame count does not match the manifest.")
        except (KeyError, StopIteration, OSError, ValueError) as exc:
            self._render_failed(
                f"Could not load matched source reference for A/B audition: {exc}")
            return

        self._source_audio = source_audio
        self._source_sample_rate = int(source_sample_rate)
        self._result = result
        self._manifest = manifest
        self._reviews = {}
        self._selected_track = None
        self.track_list.clear()
        for track in tracks:
            item = QListWidgetItem(
                str(track.get("label", track.get("mode", "Track"))))
            item.setData(Qt.ItemDataRole.UserRole, track.get("mode"))
            item.setToolTip(str(track.get("description", "")))
            self.track_list.addItem(item)

        source = manifest.get("source", {})
        self.summary.setText(
            f"{result.get('fragment_count', 0)} FRAGMENTS  ·  {len(tracks)} RENDERS  ·  "
            f"{int(source.get('sample_rate', 0)):,} Hz  ·  "
            f"SEED {manifest.get('seed', '—')}  ·  "
            f"{str(result.get('source_fingerprint', ''))[:18]}…"
        )
        self._populate_fragments()
        self.open_report_button.setEnabled(
            Path(result["report_path"]).is_file())
        self.open_folder_button.setEnabled(Path(result["output_dir"]).is_dir())
        self.save_review_button.setEnabled(True)
        self.status.setText(
            f"Listening set ready · {result.get('output_dir')} · "
            "Compare each render at the matched playback level."
        )
        if self.track_list.count():
            self.track_list.setCurrentRow(0)

    def _render_failed(self, error: object) -> None:
        self._worker = None
        self._set_busy(False)
        message = str(error).split("\n\n", 1)[0]
        self.status.setText(f"LISTENING SET FAILED · {message}")
        QMessageBox.warning(self, "Break Listening Lab", message)

    def _populate_fragments(self) -> None:
        fragments = self._manifest.get("fragments", [])
        self.fragment_table.setRowCount(len(fragments))
        for row, fragment in enumerate(fragments):
            values = (
                fragment.get("short_id", ""),
                f"{int(fragment.get('source_start_frame', 0)):,}–"
                f"{int(fragment.get('source_end_frame', 0)):,}",
                f"{float(fragment.get('duration_ms', 0.0)):.2f} ms",
                f"{float(fragment.get('rms', 0.0)):.4f}",
                f"{float(fragment.get('crest_factor', 0.0)):.2f}",
                str(fragment.get("split_method", "")),
            )
            for column, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                cell.setToolTip(str(fragment.get("fragment_id", "")))
                self.fragment_table.setItem(row, column, cell)

    def _store_review(self) -> None:
        if self._selected_track is None:
            return
        mode = str(self._selected_track.get("mode", ""))
        if mode:
            self._reviews[mode] = {
                "rating": int(self.rating.currentData() or 0),
                "rating_label": self.rating.currentText(),
                "notes": self.review_notes.toPlainText().strip(),
            }

    def _restore_review(self, mode: str) -> None:
        self._loading_review = True
        review = self._reviews.get(mode, {})
        index = self.rating.findData(int(review.get("rating", 0)))
        self.rating.setCurrentIndex(max(0, index))
        self.review_notes.setPlainText(str(review.get("notes", "")))
        self._loading_review = False

    def _track_selected(self, row: int) -> None:
        if self._loading_review:
            return
        if self._selected_track is not None:
            self._store_review()
        if row < 0 or self._result is None:
            self._selected_track = None
            self._current_audio = None
            self.play_button.setEnabled(False)
            self.preview.set_audio(None)
            return
        tracks = self._result.get("tracks", [])
        if row >= len(tracks):
            return
        track = tracks[row]
        self._selected_track = track
        try:
            audio_path = Path(
                self._result["output_dir"]) / str(track["filename"])
            audio, sample_rate = read_wav(audio_path)
        except (KeyError, OSError, ValueError) as exc:
            self.status.setText(f"Could not load selected render: {exc}")
            self._current_audio = None
            self.play_button.setEnabled(False)
            return

        self._current_audio = audio
        self._current_sample_rate = int(sample_rate)
        markers = sorted({
            int(segment.get("output_start_frame", 0))
            for segment in track.get("segments", [])
            if int(segment.get("output_start_frame", 0)) > 0
        })
        self.preview.set_audio(audio, sample_rate, markers)
        level = track.get("level", {})
        match = str(level.get("match_status", "unknown")
                    ).replace("-", " ").upper()
        delta = float(level.get("level_delta_db", 0.0))
        gaps = track.get("gaps", [])
        gap_ms = sum(
            max(0, int(end) - int(start)) / sample_rate * 1000.0
            for start, end in gaps
        )
        transitions = track.get("transitions", [])
        crossfade_ms = sum(
            max(0, int(item.get("end_frame", 0)) -
                int(item.get("start_frame", 0)))
            / sample_rate * 1000.0
            for item in transitions
        )
        transition_note = (
            f"  ·  {len(transitions)} equal-power handoffs / {crossfade_ms:.1f} ms overlap"
            if transitions else ""
        )
        self.track_description.setText(
            f"{track.get('description', '')}\n"
            f"{float(track.get('duration_seconds', 0.0)):.3f} s  ·  "
            f"{len(track.get('segments', []))} placements  ·  "
            f"{gap_ms:.1f} ms intentional silence{transition_note}"
        )
        self.metrics.setText(
            f"ACTIVE RMS {float(level.get('active_rms_dbfs', -240.0)):.2f} dBFS  ·  "
            f"PEAK {float(level.get('peak_dbfs', -240.0)):.2f} dBFS  ·  "
            f"RMS Δ {delta:+.2f} dB  ·  {match}"
        )
        self._populate_lineage(track)
        self.play_button.setEnabled(True)
        self._update_fragment_audition_state()
        self._restore_review(str(track.get("mode", "")))

    def _populate_lineage(self, track: dict[str, Any]) -> None:
        segments = track.get("segments", [])
        self.lineage_table.setRowCount(len(segments))
        for row, segment in enumerate(segments):
            ancestry = segment.get("ancestry")
            ancestry_text = (
                " → ".join(str(item) for item in ancestry)
                if ancestry else "source fragment"
            )
            values = (
                segment.get("short_id", ""),
                f"{int(segment.get('source_start_frame', 0)):,}–"
                f"{int(segment.get('source_end_frame', 0)):,}",
                f"{int(segment.get('output_start_frame', 0)):,}–"
                f"{int(segment.get('output_end_frame', 0)):,}",
                segment.get("gesture", "source"),
                ancestry_text,
            )
            for column, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                cell.setToolTip(str(segment.get("fragment_id", "")))
                self.lineage_table.setItem(row, column, cell)
        if segments:
            self.lineage_table.selectRow(0)
        else:
            self._update_fragment_audition_state()

    def _lineage_selection_changed(self) -> None:
        self._update_fragment_audition_state()

    def _selected_fragment_placement(self) -> dict[str, Any] | None:
        if self._selected_track is None:
            return None
        segments = self._selected_track.get("segments", [])
        row = self.lineage_table.currentRow()
        if not 0 <= row < len(segments):
            return None
        return segments[row]

    def _update_fragment_audition_state(self) -> None:
        available = (
            self._source_audio is not None
            and self._current_audio is not None
            and self._selected_track is not None
            and self._selected_track.get("mode") != "source_reference"
            and self._selected_fragment_placement() is not None
        )
        for button in (
            self.play_source_fragment_button,
            self.play_output_fragment_button,
            self.play_ab_pair_button,
        ):
            button.setEnabled(bool(available))

    @staticmethod
    def _player_layout(audio: np.ndarray) -> np.ndarray:
        samples = np.asarray(audio, dtype=np.float32)
        if samples.ndim == 2 and samples.shape[1] == 1:
            return samples[:, 0]
        return samples

    def _get_fragment_a_b_buffers(
        self,
    ) -> tuple[np.ndarray, np.ndarray] | None:
        segment = self._selected_fragment_placement()
        if (
            segment is None
            or self._source_audio is None
            or self._current_audio is None
        ):
            return None
        source_start = int(segment.get("source_start_frame", -1))
        source_end = int(segment.get("source_end_frame", -1))
        output_start = int(segment.get("output_start_frame", -1))
        output_end = int(segment.get("output_end_frame", -1))
        if (
            source_start < 0
            or source_end <= source_start
            or source_end > len(self._source_audio)
            or output_start < 0
            or output_end <= output_start
            or output_end > len(self._current_audio)
        ):
            self.status.setText(
                "Selected lineage placement has invalid frame bounds.")
            return None
        source_fragment = np.ascontiguousarray(
            self._source_audio[source_start:source_end]
        )
        output_fragment = np.ascontiguousarray(
            self._current_audio[output_start:output_end]
        )
        if len(source_fragment) == 0 or len(output_fragment) == 0:
            self.status.setText("Selected lineage placement is empty.")
            return None
        return source_fragment, output_fragment

    def _start_fragment_audition(self, audio: np.ndarray, label: str) -> None:
        samples = np.asarray(audio, dtype=np.float32)
        if self.repeat_audition.isChecked():
            if samples.ndim == 1:
                samples = np.tile(samples, 4)
            else:
                samples = np.tile(samples, (4, 1))
        try:
            self.player.start(
                self._player_layout(samples), self._current_sample_rate
            )
        except Exception as exc:
            QMessageBox.warning(self, "Fragment audition", str(exc))
            self.status.setText(f"Fragment audition unavailable · {exc}")
            return
        self.stop_button.setEnabled(True)
        self.status.setText(label)

    def _play_source_fragment(self) -> None:
        buffers = self._get_fragment_a_b_buffers()
        if buffers is None:
            return
        self._start_fragment_audition(
            buffers[0], "Playing A · matched source-reference fragment.")

    def _play_output_fragment(self) -> None:
        buffers = self._get_fragment_a_b_buffers()
        if buffers is None:
            return
        self._start_fragment_audition(
            buffers[1], "Playing B · reassembled output placement.")

    def _play_ab_pair(self) -> None:
        buffers = self._get_fragment_a_b_buffers()
        if buffers is None:
            return
        source, output = buffers
        if source.ndim == 1:
            gap = np.zeros(
                max(1, round(self._current_sample_rate * 0.20)), dtype=np.float32)
        else:
            gap = np.zeros(
                (max(1, round(self._current_sample_rate * 0.20)),
                 source.shape[1]),
                dtype=np.float32,
            )
        pair = np.concatenate((source, gap, output), axis=0)
        self._start_fragment_audition(
            pair, "Playing A → B · source fragment, then its reassembled placement.")

    def _play_selected(self) -> None:
        if self._current_audio is None:
            return
        audio = self._current_audio
        if audio.ndim == 2 and audio.shape[1] == 1:
            audio = audio[:, 0]
        try:
            self.player.start(audio, self._current_sample_rate)
        except Exception as exc:
            QMessageBox.warning(self, "Audio playback", str(exc))
            self.status.setText(f"Playback unavailable · {exc}")
            return
        self.stop_button.setEnabled(True)
        if self._selected_track:
            self.status.setText(
                f"Playing {self._selected_track.get('label', 'render')}.")

    def _stop_playback(self) -> None:
        try:
            self.player.stop()
        except Exception:
            pass
        self.stop_button.setEnabled(False)
        if self._selected_track:
            self.status.setText(
                f"Selected · {self._selected_track.get('label', 'render')}.")

    def _save_review(self) -> None:
        if self._result is None:
            return
        self._store_review()
        output_dir = Path(self._result["output_dir"])
        payload = {
            "format": "eli_lab_reawarp_break_listening_evaluation",
            "version": 1,
            "source_fingerprint": self._result.get("source_fingerprint"),
            "seed": self._manifest.get("seed"),
            "reviews": self._reviews,
            "note": (
                "Human listening observations only. Ratings are not an automatic "
                "quality score and do not select a preferred render."
            ),
        }
        destination = output_dir / "listening_evaluation.json"
        try:
            destination.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False,
                           allow_nan=False) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            QMessageBox.warning(self, "Save listening review", str(exc))
            return
        self.status.setText(f"Listening review saved · {destination}")

    def _open_report(self) -> None:
        if self._result is not None:
            path = Path(self._result["report_path"])
            if path.is_file():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _open_output_folder(self) -> None:
        if self._result is not None:
            path = Path(self._result["output_dir"])
            if path.is_dir():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
