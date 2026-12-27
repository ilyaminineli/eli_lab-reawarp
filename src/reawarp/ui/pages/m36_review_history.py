"""Project-scoped M36 review history inspector."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QRunnable, Qt, Signal, Slot, QThreadPool
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from reawarp.composition.m36_reviews import M36ReviewStore


class _ArchiveExportSignals(QObject):
    finished = Signal(str)
    failed = Signal(str)


class _ArchiveExportWorker(QRunnable):
    def __init__(self, project: Any, destination: Path) -> None:
        super().__init__()
        self.project = project
        self.destination = destination
        self.signals = _ArchiveExportSignals()

    @Slot()
    def run(self) -> None:
        try:
            output = self.project.export(self.destination)
        except Exception as exc:
            self.signals.failed.emit(str(exc))
        else:
            self.signals.finished.emit(str(output))


class M36ReviewHistoryDialog(QDialog):
    """Inspect, export and explicitly delete project-scoped M36 review records."""

    archiveExportFinished = Signal(str)
    archiveExportFailed = Signal(str)

    def __init__(self, project: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project = project
        self.store = M36ReviewStore()
        self.dirty = False
        self._archive_worker: _ArchiveExportWorker | None = None
        self.setWindowTitle("Reawarp — M36 Review History")
        self.resize(880, 600)

        root = QVBoxLayout(self)
        heading = QLabel("PROJECT REVIEW HISTORY")
        heading.setObjectName("sectionTitle")
        root.addWidget(heading)
        self.status = QLabel(
            "Reviews are stored in this project's metadata. Deletion changes the "
            "current in-memory project; export a project archive to persist that change."
        )
        self.status.setWordWrap(True)
        self.status.setObjectName("muted")
        root.addWidget(self.status)

        body = QHBoxLayout()
        self.review_list = QListWidget()
        self.review_list.setMinimumWidth(300)
        self.review_list.currentItemChanged.connect(self._selection_changed)
        body.addWidget(self.review_list, 1)

        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setPlaceholderText("Select a review to inspect its provenance.")
        body.addWidget(self.details, 2)
        root.addLayout(body, 1)

        actions = QHBoxLayout()
        self.export_button = QPushButton("EXPORT REVIEWS JSON…")
        self.archive_button = QPushButton("EXPORT PROJECT ARCHIVE…")
        self.delete_button = QPushButton("DELETE SELECTED")
        self.close_button = QPushButton("CLOSE")
        self.export_button.clicked.connect(self._export)
        self.archive_button.clicked.connect(self._export_archive)
        self.delete_button.clicked.connect(self._delete_selected)
        self.close_button.clicked.connect(self.accept)
        actions.addWidget(self.export_button)
        actions.addWidget(self.archive_button)
        actions.addWidget(self.delete_button)
        actions.addStretch(1)
        actions.addWidget(self.close_button)
        root.addLayout(actions)
        self._refresh()

    def _refresh(self, selected_id: str | None = None) -> None:
        records = self.store.list_reviews(self.project)
        self.review_list.blockSignals(True)
        self.review_list.clear()
        for record in records:
            decision = record.get("decision", {})
            proposal = record.get("proposal", {})
            candidate = proposal.get("candidate", {})
            phrase_id = proposal.get("phrase_id", "unknown phrase")
            operation = candidate.get("operation", "unknown operation")
            status = str(record.get("status", "unknown")).upper()
            rationale = str(decision.get("rationale", "")).strip()
            suffix = f" — {rationale[:54]}" if rationale else ""
            item = QListWidgetItem(
                f"{status} · {phrase_id} · {operation}{suffix}"
            )
            item.setData(Qt.ItemDataRole.UserRole, record["review_id"])
            self.review_list.addItem(item)
            if record["review_id"] == selected_id:
                self.review_list.setCurrentItem(item)
        self.review_list.blockSignals(False)
        if self.review_list.currentItem() is None and self.review_list.count():
            self.review_list.setCurrentRow(0)
        self.delete_button.setEnabled(self.review_list.currentItem() is not None)
        self.export_button.setEnabled(bool(records))
        if not records:
            self.details.setPlainText("No M36 review decisions are recorded in this project.")
        else:
            self._selection_changed(self.review_list.currentItem(), None)

    def _selection_changed(self, item, _previous) -> None:
        if item is None:
            self.details.clear()
            self.delete_button.setEnabled(False)
            return
        review_id = str(item.data(Qt.ItemDataRole.UserRole))
        record = self.store.get_review(self.project, review_id)
        if record is None:
            self.details.setPlainText("This review record is no longer available.")
            self.delete_button.setEnabled(False)
            return
        self.details.setPlainText(
            json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False)
        )
        self.delete_button.setEnabled(True)

    def _export(self) -> None:
        if not self.store.list_reviews(self.project):
            return
        default_path = Path.cwd() / "reawarp-m36-reviews.json"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export project review history",
            str(default_path),
            "JSON files (*.json)",
        )
        if not path:
            return
        destination = Path(path)
        if destination.suffix.lower() != ".json":
            destination = destination.with_suffix(".json")
        try:
            payload = self.store.export_reviews(self.project)
            destination.write_text(
                json.dumps(
                    payload, indent=2, ensure_ascii=False, allow_nan=False
                ) + "\n",
                encoding="utf-8",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Review export failed", str(exc))
            return
        self.status.setText(f"Exported {len(payload['records'])} review(s) to {destination}")

    def _export_archive(self) -> None:
        if self._archive_worker is not None:
            return
        parent = QFileDialog.getExistingDirectory(
            self,
            "Choose a folder for the Reawarp project archive",
            str(Path.cwd()),
        )
        if not parent:
            return
        title = str(self.project.to_score().title or "Reawarp")
        slug = (
            "".join(
                character if character.isascii()
                and (character.isalnum() or character in "-_")
                else "-"
                for character in title
            ).strip("-_")
            or "Reawarp"
        )
        destination = Path(parent) / f"{slug}_Reawarp_Project"
        suffix = 2
        while destination.exists():
            destination = Path(parent) / f"{slug}_Reawarp_Project_{suffix:02d}"
            suffix += 1

        self._set_archive_busy(True)
        self.status.setText(
            "Exporting a restorable project archive, including stems, Score and review history…"
        )
        worker = _ArchiveExportWorker(self.project, destination)
        self._archive_worker = worker
        worker.signals.finished.connect(self._archive_export_finished)
        worker.signals.failed.connect(self._archive_export_failed)
        QThreadPool.globalInstance().start(worker)

    def _set_archive_busy(self, busy: bool) -> None:
        self.review_list.setEnabled(not busy)
        self.export_button.setEnabled(not busy and bool(self.store.list_reviews(self.project)))
        self.archive_button.setEnabled(not busy)
        self.delete_button.setEnabled(
            not busy and self.review_list.currentItem() is not None
        )
        self.close_button.setEnabled(not busy)

    def _archive_export_finished(self, destination: str) -> None:
        self._archive_worker = None
        self.dirty = False
        self._set_archive_busy(False)
        self.status.setText(
            f"Exported restorable Reawarp project archive to {destination}"
        )
        self.archiveExportFinished.emit(destination)

    def _archive_export_failed(self, message: str) -> None:
        self._archive_worker = None
        self._set_archive_busy(False)
        QMessageBox.critical(self, "Project archive export failed", message)
        self.status.setText(
            "Project archive export failed. The current in-memory review history is unchanged."
        )
        self.archiveExportFailed.emit(message)

    def _delete_selected(self) -> None:
        item = self.review_list.currentItem()
        if item is None:
            return
        review_id = str(item.data(Qt.ItemDataRole.UserRole))
        record = self.store.get_review(self.project, review_id)
        if record is None:
            self._refresh()
            return
        decision = record.get("decision", {}).get("decision", "unknown")
        answer = QMessageBox.question(
            self,
            "Delete project review?",
            "Delete this review record from the current project metadata? "
            "This cannot be undone unless it was exported first.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self.store.delete_review(self.project, review_id):
            self.dirty = True
            self._refresh()
            self.status.setText(
                f"Deleted {decision} review {review_id}. "
                "Export a project archive to persist the deletion."
            )


__all__ = ["M36ReviewHistoryDialog"]
