"""Human review surface for non-destructive M45 Generator development."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class GeneratorDevelopmentReviewDialog(QDialog):
    """Show M45 provenance and allow matched-level source/candidate audition."""

    auditionRequested = Signal(str)

    def __init__(
        self,
        source_project,
        result,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("REAWARP · M45 DEVELOPMENT REVIEW")
        self.setMinimumSize(620, 470)
        self.resize(720, 560)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(10)

        heading = QLabel("DEVELOPMENT REVIEW")
        heading.setObjectName("sectionHeading")
        root.addWidget(heading)

        state = getattr(result, "state", None)
        record = getattr(result, "record", None)
        decisions = tuple(getattr(record, "decisions", ()) or ())
        self.summary = QLabel(
            f"M45 {str(getattr(state, 'status', 'unknown')).upper()}  ·  "
            f"{len(decisions)} recorded decisions  ·  "
            "the generated source remains unchanged"
        )
        self.summary.setWordWrap(True)
        self.summary.setObjectName("muted")
        root.addWidget(self.summary)

        source_project_label = self._project_summary("SOURCE", source_project)
        candidate_project_label = self._project_summary(
            "DEVELOPED CANDIDATE", result.project
        )
        root.addWidget(source_project_label)
        root.addWidget(candidate_project_label)

        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setObjectName("generatorDevelopmentDetails")
        self.details.setPlainText(self._format_decisions(decisions, record))
        root.addWidget(self.details, 1)

        note = QLabel(
            "Audition both versions before continuing. Marking this review complete "
            "does not replace the source; acceptance is a separate action."
        )
        note.setWordWrap(True)
        note.setObjectName("muted")
        root.addWidget(note)

        actions = QHBoxLayout()
        actions.addStretch(1)
        self.play_source_button = QPushButton("PLAY SOURCE")
        self.play_source_button.clicked.connect(
            lambda: self.auditionRequested.emit("source")
        )
        actions.addWidget(self.play_source_button)

        self.play_candidate_button = QPushButton("PLAY DEVELOPED")
        self.play_candidate_button.clicked.connect(
            lambda: self.auditionRequested.emit("candidate")
        )
        actions.addWidget(self.play_candidate_button)

        self.close_button = QPushButton("CLOSE")
        self.close_button.clicked.connect(self.reject)
        actions.addWidget(self.close_button)

        self.mark_reviewed_button = QPushButton("MARK REVIEWED  →")
        self.mark_reviewed_button.setObjectName("primaryAction")
        self.mark_reviewed_button.clicked.connect(self.accept)
        actions.addWidget(self.mark_reviewed_button)
        root.addLayout(actions)

    @staticmethod
    def _project_summary(label: str, project) -> QLabel:
        config = getattr(project, "config", None)
        bpm = getattr(config, "bpm", None)
        duration = getattr(project, "duration", None)
        sample_rate = getattr(project, "sample_rate", None)
        stems = tuple(getattr(project, "stems", {}) or ())
        bpm_text = f"{float(bpm):g} BPM" if bpm is not None else "BPM —"
        duration_text = f"{float(duration):.1f} s" if duration is not None else "duration —"
        rate_text = f"{int(sample_rate):,} Hz" if sample_rate is not None else "sample rate —"
        return QLabel(
            f"{label}  ·  {duration_text}  ·  {bpm_text}  ·  {rate_text}  ·  "
            f"{len(stems)} stems"
        )

    @staticmethod
    def _format_decisions(decisions, record) -> str:
        lines = [
            "M45 DECISION LOG",
            "─" * 54,
            "",
        ]
        if not decisions:
            lines.append("No individual decisions were recorded for this session.")
        for decision in decisions:
            target = str(getattr(decision, "target_kind", "target"))
            target_id = getattr(decision, "target_id", None)
            operation = (
                f"{getattr(decision, 'operation', 'unknown')}@"
                f"{getattr(decision, 'operation_version', '?')}"
            )
            lines.append(
                f"{getattr(decision, 'decision_index', '?'):>3}. "
                f"{operation}  ·  {target}"
                + (f" / {target_id}" if target_id else "")
            )
            lines.append(
                f"     Outcome: {str(getattr(decision, 'outcome', 'unknown')).upper()}"
            )
            reason = str(getattr(decision, "reason", "")).strip()
            if reason:
                lines.append(f"     Rationale: {reason}")
            changed = tuple(getattr(decision, "changed_dimensions", ()) or ())
            preserved = tuple(getattr(decision, "preserved_dimensions", ()) or ())
            if changed:
                lines.append("     Changed: " + ", ".join(changed))
            if preserved:
                lines.append("     Preserved: " + ", ".join(preserved))
            candidate_ids = tuple(getattr(decision, "candidate_ids", ()) or ())
            selected = getattr(decision, "selected_candidate_id", None)
            if candidate_ids:
                lines.append("     Candidates: " + ", ".join(candidate_ids))
            if selected:
                lines.append(f"     Selected: {selected}")
            lines.append("")

        stop_reason = str(getattr(record, "stop_reason", "") or "").strip()
        if stop_reason:
            lines.extend(["SESSION STOP REASON", stop_reason, ""])
        notes = tuple(getattr(record, "human_review_notes", ()) or ())
        if notes:
            lines.extend(["RECORDED REVIEW NOTES", *notes, ""])
        return "\n".join(lines)
