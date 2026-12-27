"""Local sample and stem library workspace."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import QThreadPool, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
    QInputDialog,
    QToolButton,
)

from reawarp.samples.io import read_sample
from reawarp.samples.catalog import BundledSample, discover_bundled_samples
from reawarp.samples.iro import IROAsset, load_iro_assets, verify_iro_assets
from reawarp.ui.visualization import AudioPreview
from reawarp.ui.workers import RenderWorker


class LibraryPage(QWidget):
    """Browse, index, search, audition and route sources into the Generator."""

    sampleSelected = Signal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from reawarp.library.store import default_database_path
        from reawarp.samples.catalog import SAMPLE_ROOT

        self._worker: RenderWorker | None = None
        layout = QVBoxLayout(self)
        heading = QLabel("LOCAL MATERIAL / STEM LIBRARY")
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)
        self.database_label = QLabel(str(default_database_path()))
        self.database_label.setObjectName("muted")
        layout.addWidget(self.database_label)

        self.management_toggle = QToolButton()
        self.management_toggle.setObjectName("libraryManagementToggle")
        self.management_toggle.setText("MATERIAL MANAGEMENT")
        self.management_toggle.setCheckable(True)
        self.management_toggle.setChecked(False)
        self.management_toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.management_toggle.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self.management_toggle.setToolTip(
            "Index, import and organise material sources."
        )
        self.management_panel = QWidget()
        self.management_panel.setObjectName("libraryManagementPanel")
        self.management_panel.setVisible(False)
        management_layout = QVBoxLayout(self.management_panel)
        management_layout.setContentsMargins(0, 0, 0, 0)
        management_layout.setSpacing(7)
        self.management_toggle.toggled.connect(
            self.management_panel.setVisible
        )
        self.management_toggle.toggled.connect(
            lambda expanded: self.management_toggle.setArrowType(
                Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
            )
        )
        layout.addWidget(self.management_toggle)
        layout.addWidget(self.management_panel)

        folder_row = QHBoxLayout()
        self.folder = QLineEdit(str(SAMPLE_ROOT))
        self.folder.setPlaceholderText(
            "Choose a sample or project folder to index")
        self.folder.setToolTip(
            "Defaults to the repository's complete samples/ corpus, including Breaks and IRO packs."
        )
        folder_row.addWidget(self.folder, 1)
        browse = QPushButton("BROWSE…")
        browse.clicked.connect(self._browse_folder)
        folder_row.addWidget(browse)
        self.index_button = QPushButton("INDEX FOLDER")
        self.index_button.clicked.connect(self._index_folder)
        folder_row.addWidget(self.index_button)
        self.index_corpus_button = QPushButton("INDEX ALL SAMPLES")
        self.index_corpus_button.setToolTip(
            "Index every playable asset below the bundled samples/ folder, including break families and IRO packs."
        )
        self.index_corpus_button.clicked.connect(self._index_sample_corpus)
        folder_row.addWidget(self.index_corpus_button)
        management_layout.addLayout(folder_row)

        external_row = QHBoxLayout()
        external_row.addWidget(QLabel("OPENAI SOUND / EXTERNAL GENERATION"))
        self.external_surface = QComboBox()
        self.external_surface.addItem("SURFACE NOT RECORDED", None)
        self.external_surface.addItem("CHATGPT WORK", "chatgpt_work")
        self.external_surface.addItem("CODEX", "codex")
        external_row.addWidget(self.external_surface)
        self.external_prompt = QPlainTextEdit()
        self.external_prompt.setPlaceholderText(
            "Exact generation prompt (optional; leave blank if unavailable)"
        )
        self.external_prompt.setMaximumHeight(58)
        external_row.addWidget(self.external_prompt, 2)
        self.external_import_button = QPushButton("IMPORT GENERATED AUDIO…")
        self.external_import_button.setToolTip(
            "Index an audio file you generated and downloaded yourself. "
            "No network connection or automated generation is used."
        )
        self.external_import_button.clicked.connect(self._choose_openai_sound_file)
        external_row.addWidget(self.external_import_button)
        management_layout.addLayout(external_row)

        material_row = QHBoxLayout()
        material_row.addWidget(QLabel("OTHER MATERIAL ORIGINS"))
        material_row.addStretch(1)
        self.material_import_button = QPushButton("IMPORT MATERIAL…")
        self.material_import_button.setToolTip(
            "Import field recordings, found audio, internal synthesis or other "
            "local material with an explicitly selected origin."
        )
        self.material_import_button.clicked.connect(self._choose_material_file)
        material_row.addWidget(self.material_import_button)
        management_layout.addLayout(material_row)

        search_row = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText(
            "Find by filename, path, metadata, or tags")
        search_row.addWidget(self.query, 1)
        self.asset_type = QComboBox()
        self.asset_type.addItems(["all", "sample", "stem", "master"])
        search_row.addWidget(self.asset_type)
        self.role = QComboBox()
        self.role.addItems(
            [
                "all",
                "kick",
                "snare",
                "hat",
                "break",
                "melody",
                "ambience",
                "noise_texture",
                "event_texture",
                "event_loop",
                "one_shot",
                "rendered_loop",
                "rendered_stem",
                "math_entity",
            ]
        )
        search_row.addWidget(self.role)
        self.tags = QLineEdit()
        self.tags.setPlaceholderText("required tags, comma separated")
        search_row.addWidget(self.tags)
        search_button = QPushButton("SEARCH")
        search_button.clicked.connect(self._search)
        search_row.addWidget(search_button)
        self.similar_button = QPushButton("SIMILAR")
        self.similar_button.setToolTip(
            "Find assets with similar timbral and rhythmic descriptors."
        )
        self.similar_button.clicked.connect(self._search_similar)
        search_row.addWidget(self.similar_button)
        self.bundled_button = QPushButton("BUNDLED SAMPLES")
        self.bundled_button.setToolTip(
            "Browse the audio files already shipped in samples/ without indexing them first."
        )
        self.bundled_button.clicked.connect(self._browse_bundled_samples)
        search_row.addWidget(self.bundled_button)
        layout.addLayout(search_row)

        iro_row = QHBoxLayout()
        self.iro_source = QComboBox()
        self.iro_source.addItems(
            ["ALL IRO", "DRUM KIT", "MATH ENTITIES", "SOUND LAB", "SOUND FX"]
        )
        iro_row.addWidget(QLabel("IRO CATALOG"))
        iro_row.addWidget(self.iro_source, 1)
        self.iro_search = QLineEdit()
        self.iro_search.setPlaceholderText(
            "family, articulation or asset name")
        iro_row.addWidget(self.iro_search, 2)
        self.iro_load_button = QPushButton("BROWSE IRO")
        self.iro_load_button.clicked.connect(self._search_iro)
        iro_row.addWidget(self.iro_load_button)
        self.iro_verify_button = QPushButton("VERIFY HASHES")
        self.iro_verify_button.clicked.connect(self._verify_iro)
        iro_row.addWidget(self.iro_verify_button)
        management_layout.addLayout(iro_row)

        collection_row = QHBoxLayout()
        self.collections = QComboBox()
        self.collections.setMinimumWidth(180)
        collection_row.addWidget(self.collections, 1)
        create_collection = QPushButton("NEW COLLECTION")
        create_collection.clicked.connect(self._create_collection)
        collection_row.addWidget(create_collection)
        add_collection = QPushButton("ADD SELECTED")
        add_collection.clicked.connect(self._add_to_collection)
        collection_row.addWidget(add_collection)
        show_collection = QPushButton("SHOW")
        show_collection.clicked.connect(self._show_collection)
        collection_row.addWidget(show_collection)
        management_layout.addLayout(collection_row)

        self.results = QComboBox()
        self.results.currentIndexChanged.connect(self._preview_selected)
        layout.addWidget(self.results)
        self._iro_assets: dict[str, IROAsset] = {}
        self._bundled_assets: dict[str, BundledSample] = {}
        self._library_results: dict[str, Any] = {}
        self._result_source = "library"
        use_row = QHBoxLayout()
        use_row.addWidget(QLabel("USE SELECTED IN GENERATOR"))
        self.use_role = QComboBox()
        self.use_role.addItem("AUTO-DETECT ROLE", "auto")
        for role, label in (
            ("kick", "KICK"),
            ("snare", "SNARE / CLAP"),
            ("hat", "HAT / CYMBAL"),
            ("break", "BREAK / PHRASE"),
            ("sound_object", "SOUND OBJECT / FX / ENTITY"),
        ):
            self.use_role.addItem(label, role)
        use_row.addWidget(self.use_role)
        self.use_generator_button = QPushButton("SEND TO GENERATOR →")
        self.use_generator_button.clicked.connect(self._use_in_generator)
        use_row.addWidget(self.use_generator_button)
        layout.addLayout(use_row)
        self.details = QLabel(
            "Index an audio folder to search samples, generated stems, and project masters."
        )
        self.details.setObjectName("muted")
        self.details.setWordWrap(True)
        layout.addWidget(self.details)
        evidence_header = QHBoxLayout()
        evidence_heading = QLabel("MATERIAL / RETRIEVAL EVIDENCE")
        evidence_heading.setObjectName("sectionTitle")
        evidence_header.addWidget(evidence_heading, 1)
        self.annotate_button = QPushButton("ADD HUMAN NOTE…")
        self.annotate_button.setToolTip(
            "Append a human curatorial note to the selected indexed material."
        )
        self.annotate_button.clicked.connect(self._add_human_annotation)
        self.annotate_button.setEnabled(False)
        evidence_header.addWidget(self.annotate_button)
        layout.addLayout(evidence_header)
        self.evidence_panel = QPlainTextEdit()
        self.evidence_panel.setReadOnly(True)
        self.evidence_panel.setMaximumHeight(132)
        self.evidence_panel.setPlaceholderText(
            "Select an indexed asset to inspect index tags, computed descriptors, "
            "retrieval differences and analysis provenance."
        )
        layout.addWidget(self.evidence_panel)
        self.preview = AudioPreview()
        layout.addWidget(self.preview, 1)
        self._refresh_collections()

    def _use_in_generator(self) -> None:
        asset_id = self.results.currentData()
        if not asset_id:
            self.details.setText(
                "Select a playable sample before sending it to the Generator."
            )
            return

        selected_role = str(self.use_role.currentData() or "auto")
        path: Path
        inferred_role: str | None = None
        if self._result_source == "bundled":
            asset = self._bundled_assets.get(str(asset_id))
            if asset is None:
                return
            path = asset.path
            inferred_role = asset.role
        elif self._result_source == "iro":

            asset = self._iro_assets.get(str(asset_id))
            if asset is None:
                return
            if not asset.available:
                self.details.setText(
                    f"This IRO record is metadata-only; its WAV is not available: {asset.relative_path}"
                )
                return
            path = asset.path
            inferred_role = {
                "kick": "kick",
                "sub_kick": "kick",
                "snare": "snare",
                "closed_hat": "hat",
                "open_hat": "hat",
                "hat": "hat",
            }.get(asset.role)
        else:
            from reawarp.library.store import SampleLibrary

            try:
                with SampleLibrary() as library:
                    asset = library.get_asset(str(asset_id))
                if asset is None:
                    self.details.setText(
                        "The selected library asset could not be opened."
                    )
                    return
                path = Path(asset.path)
                if asset.role in {"kick", "snare", "hat", "break"}:
                    inferred_role = asset.role
            except Exception as exc:
                self.details.setText(
                    f"Could not send sample to Generator: {exc}")
                return

        if selected_role == "sound_object":
            self.sampleSelected.emit("sound_object", str(path))
            self.details.setText(
                f"SENT TO SOUND OBJECT WORKSHOP · {Path(path).name}"
            )
            return
        if selected_role == "auto":
            if inferred_role is None:
                from reawarp.samples.catalog import classify_sample_role

                inferred_role = classify_sample_role(path)
            selected_role = inferred_role or ""
        if selected_role not in {"kick", "snare", "hat", "break"}:
            self.details.setText(
                "Choose KICK, SNARE, HAT or BREAK; this asset has no reliable automatic role."
            )
            return
        self.sampleSelected.emit(selected_role, str(path))
        self.details.setText(
            f"SENT TO GENERATOR · {selected_role.upper()} · {path.name}"
        )

    def _choose_material_file(self) -> None:
        if self._worker is not None:
            return
        labels = {
            "FIELD RECORDING": "field_recording",
            "FOUND AUDIO / ARCHIVE": "found_audio",
            "INTERNAL SYNTHESIS": "internal_synthesis",
            "EXTERNAL GENERATION": "external_generation",
            "OTHER": "other",
        }
        selected, accepted = QInputDialog.getItem(
            self,
            "Material origin",
            "Choose the origin supplied by you; Reawarp will not infer it:",
            list(labels),
            0,
            False,
        )
        if not accepted:
            return
        path, _selected_filter = QFileDialog.getOpenFileName(
            self,
            "Import local sound material",
            str(Path.home()),
            "Audio files (*.wav *.wave *.flac *.ogg *.aif *.aiff);;All files (*)",
        )
        if not path:
            return
        note, _note_accepted = QInputDialog.getMultiLineText(
            self,
            "Material acquisition note",
            "Optional source/session context (not an automated interpretation):",
        )
        origin = labels[selected]
        role = self.role.currentText()
        role = None if role == "all" else role
        self.material_import_button.setEnabled(False)
        self.external_import_button.setEnabled(False)
        self.index_button.setEnabled(False)
        self.index_corpus_button.setEnabled(False)
        worker = RenderWorker(
            lambda: self._import_material_file(path, origin, note, role)
        )
        self._worker = worker
        worker.signals.finished.connect(self._material_import_finished)
        worker.signals.error.connect(self._index_failed)
        QThreadPool.globalInstance().start(worker)
        self.details.setText(
            f"Importing {Path(path).name} · origin declared as {origin}…"
        )

    @staticmethod
    def _import_material_file(
        path: str, origin: str, note: str, role: str | None
    ) -> Any:
        from reawarp.library.acquisition import import_material_asset
        from reawarp.library.store import SampleLibrary

        details = {"creator_note": note.strip()} if note.strip() else None
        with SampleLibrary() as library:
            return import_material_asset(
                library,
                path,
                origin=origin,
                details=details,
                role=role,
            )

    def _material_import_finished(self, asset: object) -> None:
        self._worker = None
        self.index_button.setEnabled(True)
        self.index_corpus_button.setEnabled(True)
        self.external_import_button.setEnabled(True)
        self.material_import_button.setEnabled(True)
        if not hasattr(asset, "asset_id"):
            self.details.setText("Material acquisition returned no indexed asset.")
            return
        self._result_source = "library"
        self._iro_assets = {}
        self._bundled_assets = {}
        self._populate_results([asset], "material imported")
        self.details.setText(
            f"IMPORTED MATERIAL · {asset.file_name} · SHA-256 {asset.sha256[:16]}… "
            "· original file preserved"
        )

    def _choose_openai_sound_file(self) -> None:
        if self._worker is not None:
            return
        path, _selected_filter = QFileDialog.getOpenFileName(
            self,
            "Import generated audio into the local material library",
            str(Path.home()),
            "Audio files (*.wav *.wave *.flac *.ogg *.aif *.aiff);;All files (*)",
        )
        if not path:
            return
        prompt = self.external_prompt.toPlainText()
        surface = self.external_surface.currentData()
        self.external_import_button.setEnabled(False)
        self.material_import_button.setEnabled(False)
        self.index_button.setEnabled(False)
        self.index_corpus_button.setEnabled(False)
        worker = RenderWorker(
            lambda: self._import_openai_sound_file(path, prompt, surface)
        )
        self._worker = worker
        worker.signals.finished.connect(self._external_import_finished)
        worker.signals.error.connect(self._index_failed)
        QThreadPool.globalInstance().start(worker)
        self.details.setText(
            f"Importing {Path(path).name} · source bytes remain untouched…"
        )

    @staticmethod
    def _import_openai_sound_file(
        path: str, prompt: str, surface: str | None
    ) -> Any:
        from reawarp.library.external_generation import import_openai_sound_asset
        from reawarp.library.store import SampleLibrary

        with SampleLibrary() as library:
            return import_openai_sound_asset(
                library,
                path,
                prompt=prompt if prompt else None,
                generation_surface=surface,
            )

    def _external_import_finished(self, asset: object) -> None:
        self._worker = None
        self.index_button.setEnabled(True)
        self.index_corpus_button.setEnabled(True)
        self.external_import_button.setEnabled(True)
        self.material_import_button.setEnabled(True)
        if not hasattr(asset, "asset_id"):
            self.details.setText("External-generation import returned no asset.")
            return
        self._result_source = "library"
        self._iro_assets = {}
        self._bundled_assets = {}
        self._populate_results([asset], "external generation imported")
        self.details.setText(
            f"IMPORTED · {asset.file_name} · SHA-256 {asset.sha256[:16]}… "
            "· original file preserved"
        )

    def _browse_bundled_samples(self) -> None:
        selected_role = self.role.currentText()
        catalog = discover_bundled_samples(
            role=None if selected_role == "all" else selected_role
        )
        query = self.query.text().strip().casefold()
        if query:
            catalog = [
                item
                for item in catalog
                if query in f"{item.label} {item.relative_path} {item.role}".casefold()
            ]
        self._bundled_assets = {
            f"bundled:{item.relative_path}": item for item in catalog
        }
        self._iro_assets = {}
        self._library_results = {}
        self._result_source = "bundled"
        self.results.blockSignals(True)
        self.results.clear()
        for asset_id, item in self._bundled_assets.items():
            self.results.addItem(
                f"{item.path.name} · {item.role.upper()} · {item.path.parent.name}",
                asset_id,
            )
        self.results.blockSignals(False)
        self.details.setText(
            f"{len(catalog)} bundled sample(s) · source files in samples/ · "
            "read-only · choose a role and send directly to Generator"
        )
        if catalog:
            self.results.blockSignals(True)
            self.results.setCurrentIndex(0)
            self.results.blockSignals(False)
            self._preview_selected()
        else:
            self.evidence_panel.setPlainText("No bundled samples match this filter.")
            self.preview.set_audio(None)

    def _search_iro(self) -> None:

        scope = self.iro_source.currentText()
        catalog = load_iro_assets()
        packs = {
            "DRUM KIT": {"experimental-drum-kit-211"},
            "MATH ENTITIES": {"entities"},
            "SOUND LAB": {"sound-lab-211"},
            "SOUND FX": {"sound-fx-211"},
        }
        if scope in packs:
            catalog = [item for item in catalog if item.pack in packs[scope]]
        query = self.iro_search.text().strip().lower()
        if query:
            catalog = [
                item
                for item in catalog
                if query
                in " ".join(
                    (
                        item.relative_path,
                        item.role,
                        item.family,
                        item.articulation,
                        item.pack,
                    )
                ).lower()
            ]
        self._iro_assets = {item.asset_id: item for item in catalog}
        self._bundled_assets = {}
        self._library_results = {}
        self._result_source = "iro"
        self.results.blockSignals(True)
        self.results.clear()
        for item in catalog:
            duration = (
                f"{item.duration_seconds:.2f}s"
                if item.duration_seconds is not None
                else "duration n/a"
            )
            availability = "PLAYABLE" if item.available else "INDEX ONLY · WAV MISSING"
            self.results.addItem(
                f"{item.family} · {item.articulation or item.role} · {duration} · {availability}",
                item.asset_id,
            )
        self.results.blockSignals(False)
        self.details.setText(
            f"{len(catalog)} IRO manifest entries · "
            f"{sum(item.available for item in catalog)} WAVs available · "
            f"{sum(not item.available for item in catalog)} WAVs missing · "
            "source pack metadata retained · originals are read-only"
        )
        if catalog:
            self.results.blockSignals(True)
            self.results.setCurrentIndex(0)
            self.results.blockSignals(False)
            self._preview_selected()
        else:
            self.evidence_panel.setPlainText("No IRO manifest entries match this filter.")
            self.preview.set_audio(None)

    def _verify_iro(self) -> None:
        try:
            report = verify_iro_assets()
            self.details.setText(
                f"IRO integrity · {report['verified']} verified · "
                f"{len(report['unverified'])} without supplied hash · "
                f"{len(report['missing'])} missing · {len(report['mismatched'])} mismatch"
            )
        except Exception as exc:
            self.details.setText(f"IRO integrity check failed: {exc}")

    def _browse_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Choose material folder", self.folder.text() or str(Path.cwd())
        )
        if folder:
            self.folder.setText(folder)

    @staticmethod
    def _index(folder: str) -> dict[str, Any]:
        from reawarp.library.store import SampleLibrary

        with SampleLibrary() as library:
            return library.index_directory(folder)

    @staticmethod
    def _run_sample_corpus_index() -> dict[str, Any]:
        from reawarp.library.store import SampleLibrary

        with SampleLibrary() as library:
            return library.index_sample_corpus()

    def _index_sample_corpus(self) -> None:
        if self._worker is not None:
            return
        self.index_button.setEnabled(False)
        self.index_corpus_button.setEnabled(False)
        worker = RenderWorker(self._run_sample_corpus_index)
        self._worker = worker
        worker.signals.finished.connect(self._sample_corpus_index_finished)
        worker.signals.error.connect(self._index_failed)
        QThreadPool.globalInstance().start(worker)
        self.details.setText(
            "Indexing every playable sample, break and IRO sound object in samples/…"
        )

    def _sample_corpus_index_finished(self, result: object) -> None:
        self._worker = None
        self.index_button.setEnabled(True)
        self.index_corpus_button.setEnabled(True)
        if not isinstance(result, dict):
            self.details.setText(
                "Sample-corpus index returned an unexpected result.")
            return
        by_role = result.get("by_role", {})
        role_line = " · ".join(
            f"{role}: {count}" for role, count in by_role.items()
        )
        manifest_records = result.get(
            "manifest_records", result.get("manifest_assets", 0)
        )
        manifest_indexed = int(result.get("manifest_indexed", 0))
        manifest_missing = len(result.get("manifest_missing", []))
        manifest_unindexed = len(
            result.get("manifest_available_unindexed", [])
        )
        hash_verified = len(result.get("manifest_hash_verified", []))
        hash_mismatched = len(result.get("manifest_hash_mismatched", []))
        hash_unverified = len(result.get("manifest_hash_unverified", []))
        hash_errors = len(result.get("manifest_hash_errors", []))
        iro_status = (
            f"IRO {manifest_records} manifest records · "
            f"{manifest_indexed} WAV payloads indexed · "
            f"{manifest_missing} unavailable · "
            f"SHA {hash_verified} verified / {hash_mismatched} mismatched / "
            f"{hash_unverified} unverified"
        )
        if manifest_unindexed:
            iro_status += f" · {manifest_unindexed} present but not indexed"
        if hash_errors:
            iro_status += f" · {hash_errors} SHA read error(s)"
        self.details.setText(
            f"SAMPLE CORPUS INDEXED · {result.get('indexed', 0)}/"
            f"{result.get('discovered', 0)} audio files · "
            + iro_status
            + (f" · {role_line}" if role_line else "")
            + f" · {len(result.get('errors', []))} file error(s)"
        )
        self._search()

    def _index_folder(self) -> None:
        folder = self.folder.text().strip()
        if not folder:
            self.details.setText("Choose a folder before indexing.")
            return
        if self._worker is not None:
            return
        self.index_button.setEnabled(False)
        worker = RenderWorker(lambda: self._index(folder))
        self._worker = worker
        worker.signals.finished.connect(self._index_finished)
        worker.signals.error.connect(self._index_failed)
        QThreadPool.globalInstance().start(worker)
        self.details.setText("Indexing audio assets in the local library…")

    def _index_finished(self, result: object) -> None:
        self._worker = None
        self.index_button.setEnabled(True)
        self.index_corpus_button.setEnabled(True)
        if not isinstance(result, dict):
            self.details.setText("Indexing returned an unexpected result.")
            return
        self.details.setText(
            f"Indexed {result.get('assets_indexed', 0)} assets across "
            f"{result.get('projects_indexed', 0)} projects; "
            f"{len(result.get('errors', []))} file error(s)."
        )
        self._search()

    def _index_failed(self, message: str) -> None:
        self._worker = None
        self.index_button.setEnabled(True)
        self.index_corpus_button.setEnabled(True)
        self.external_import_button.setEnabled(True)
        self.material_import_button.setEnabled(True)
        self.details.setText(f"Library indexing failed: {message}")

    @staticmethod
    def _asset_evidence_text(asset: Any) -> str:
        """Separate index metadata from computed analysis and retrieval evidence."""
        lines: list[str] = []
        tags = tuple(getattr(asset, "tags", ()) or ())
        if tags:
            lines.append("INDEX TAGS · " + ", ".join(str(item) for item in tags))
        role = getattr(asset, "role", None)
        if role:
            lines.append(f"INDEXED ROLE · {role}")
        metadata = getattr(asset, "metadata", {})
        if isinstance(metadata, dict):
            source_meta = {
                key: metadata.get(key)
                for key in (
                    "pack",
                    "family",
                    "articulation",
                    "relative_path",
                    "corpus_root",
                )
                if metadata.get(key) not in (None, "")
            }
            material_origin = metadata.get("material_origin")
            if isinstance(material_origin, dict):
                lines.append(
                    "MATERIAL ORIGIN · "
                    f"{material_origin.get('origin', 'unknown')}"
                )
                source_reference = material_origin.get("source_reference")
                if source_reference:
                    lines.append(f"SOURCE REFERENCE · {source_reference}")
                details = material_origin.get("details")
                if isinstance(details, dict) and details:
                    lines.append(
                        "ORIGIN DETAILS · "
                        + json.dumps(details, ensure_ascii=False, sort_keys=True)
                    )
            external_generation = metadata.get("external_generation")
            if isinstance(external_generation, dict):
                lines.append(
                    "EXTERNAL GENERATION · "
                    f"provider: {external_generation.get('provider', 'unknown')} · "
                    f"surface: {external_generation.get('generation_surface', 'not recorded')}"
                )
                prompt = external_generation.get("prompt")
                if isinstance(prompt, str) and prompt:
                    lines.append("GENERATION PROMPT · " + prompt)
            if source_meta:
                lines.append(
                    "SOURCE / MANIFEST METADATA · "
                    + " · ".join(
                        f"{key.replace('_', ' ')}: {value}"
                        for key, value in source_meta.items()
                    )
                )

        evidence = getattr(asset, "retrieval_evidence", None)
        if isinstance(evidence, dict):
            reference_id = str(evidence.get("reference_asset_id", "unknown"))
            method = str(evidence.get("method", "unknown"))
            lines.append(
                f"RETRIEVAL METHOD · {method} · reference asset {reference_id}"
            )
            lines.append(
                f"DESCRIPTOR PROXIMITY · similarity "
                f"{float(getattr(asset, 'similarity', 0.0) or 0.0):.4f} "
                f"· weighted distance {float(evidence.get('distance', 0.0)):.4f}"
            )
            lines.append(
                "INTERPRETATION LIMIT · descriptor proximity only; "
                "not material identity, creator intent or artistic quality."
            )
            dimensions = evidence.get("dimensions", {})
            labels = {
                "duration_seconds": ("duration", "s"),
                "spectral_centroid_hz": ("spectral centroid", "Hz"),
                "spectral_flatness": ("spectral flatness", ""),
                "spectral_rolloff85_hz": ("rolloff 85%", "Hz"),
                "rms_dbfs": ("RMS", "dBFS"),
                "zero_crossing_rate": ("zero-crossing rate", ""),
                "onset_density_per_second": ("onset density", "/s"),
                "onset_interval_cv": ("onset interval CV", ""),
                "rhythm_histogram_l1": ("rhythm histogram L1", ""),
                "tempo_bpm": ("tempo", "BPM"),
            }
            deltas = []
            for key, (name, unit) in labels.items():
                value = dimensions.get(key)
                if value is None:
                    continue
                deltas.append(
                    f"{name}: Δ {float(value):.3f}"
                    f"{(' ' + unit) if unit else ''}"
                )
            if deltas:
                lines.append("PER-DIMENSION DIFFERENCES · " + " · ".join(deltas))
        else:
            lines.append(
                "RETRIEVAL · No similarity comparison is active for this asset."
            )

        features = getattr(asset, "features", {})
        if isinstance(features, dict):
            descriptor_labels = (
                ("spectral_centroid_hz", "centroid", "Hz"),
                ("spectral_flatness", "flatness", ""),
                ("spectral_rolloff85_hz", "rolloff 85%", "Hz"),
                ("rms_dbfs", "RMS", "dBFS"),
                ("onset_density_per_second", "onset density", "/s"),
                ("tempo_bpm", "tempo", "BPM"),
            )
            descriptors = []
            for key, label, unit in descriptor_labels:
                value = features.get(key)
                if value is None:
                    continue
                descriptors.append(
                    f"{label} {float(value):.3f}"
                    f"{(' ' + unit) if unit else ''}"
                )
            if descriptors:
                lines.append("COMPUTED DESCRIPTORS · " + " · ".join(descriptors))

            analysis_io = features.get("analysis_io", {})
            if isinstance(analysis_io, dict) and analysis_io:
                decoder = str(analysis_io.get("decoder", "unknown"))
                decoder_version = analysis_io.get("decoder_version")
                resampler = str(analysis_io.get("resampler", "unknown"))
                resampler_version = analysis_io.get("resampler_version")
                lines.append(
                    "SOURCE IO · "
                    f"{decoder}{(' ' + str(decoder_version)) if decoder_version else ''} · "
                    f"{resampler}{(' ' + str(resampler_version)) if resampler_version else ''} · "
                    f"{analysis_io.get('source_sample_rate', '?')} → "
                    f"{analysis_io.get('target_sample_rate', '?')} Hz"
                )

        provenance = getattr(asset, "analysis_provenance", None)
        if isinstance(provenance, dict):
            backends = provenance.get("analysis_backends", [])
            versions = provenance.get("backend_versions", {})
            backend_text = ", ".join(
                f"{name} {versions.get(name) or 'version n/a'}"
                for name in backends
            ) or "none recorded"
            lines.append(
                "ANALYSIS PROVENANCE · "
                f"{provenance.get('extractor', 'unknown')} "
                f"v{provenance.get('extractor_version', '?')} · "
                f"config {str(provenance.get('analysis_config_sha256', ''))[:12]} · "
                f"backends {backend_text}"
            )
        return "\n".join(lines)

    def _populate_results(self, assets: list[Any], label: str) -> None:
        self._library_results = {str(asset.asset_id): asset for asset in assets}
        self.annotate_button.setEnabled(bool(assets) and self._result_source == "library")
        self.results.blockSignals(True)
        self.results.clear()
        for asset in assets:
            similarity = (
                f" · sim {asset.similarity:.3f}"
                if getattr(asset, "similarity", None) is not None
                else ""
            )
            self.results.addItem(
                f"{asset.file_name} · {asset.asset_type} · "
                f"{asset.duration_seconds:.2f}s{similarity}",
                asset.asset_id,
            )
            tooltip = self._asset_evidence_text(asset)
            if tooltip:
                self.results.setItemData(
                    self.results.count() - 1,
                    tooltip,
                    Qt.ItemDataRole.ToolTipRole,
                )
        self.results.blockSignals(False)
        self.details.setText(f"{len(assets)} {label}")
        if assets:
            # The first row may already be selected while signals were blocked
            # during population; refresh explicitly so the evidence panel never
            # remains blank on the initial result.
            self.results.blockSignals(True)
            self.results.setCurrentIndex(0)
            self.results.blockSignals(False)
            self._preview_selected()
        else:
            self.evidence_panel.setPlainText("No matching indexed assets.")
            self.preview.set_audio(None)

    def _search(self, similar_to: str | None = None) -> None:
        self._result_source = "library"
        self._iro_assets = {}
        self._bundled_assets = {}
        from reawarp.library.store import SampleLibrary

        asset_type = self.asset_type.currentText()
        role = self.role.currentText()
        tags = tuple(
            value.strip() for value in self.tags.text().split(",") if value.strip()
        )
        try:
            with SampleLibrary() as library:
                assets = library.search(
                    query=self.query.text().strip() or None,
                    asset_type=None if asset_type == "all" else asset_type,
                    role=None if role == "all" else role,
                    tags=tags,
                    similar_to=similar_to,
                    limit=100,
                )
            self._populate_results(
                assets, "similar asset(s)" if similar_to else "matching asset(s)"
            )
        except Exception as exc:
            self.evidence_panel.setPlainText("Retrieval evidence is unavailable.")
            self.details.setText(f"Library search failed: {exc}")

    def _search_similar(self) -> None:
        asset_id = self.results.currentData()
        if not asset_id:
            self.details.setText(
                "Select an indexed asset before searching for similar material."
            )
            return
        self._search(similar_to=str(asset_id))

    def _refresh_collections(self) -> None:
        from reawarp.library.store import SampleLibrary

        try:
            with SampleLibrary() as library:
                collections = library.collections()
            selected = (
                self.collections.currentText() if hasattr(self, "collections") else ""
            )
            self.collections.blockSignals(True)
            self.collections.clear()
            for collection in collections:
                self.collections.addItem(
                    f"{collection['name']} · {collection['asset_count']}",
                    collection["name"],
                )
            if selected:
                index = self.collections.findData(selected)
                if index >= 0:
                    self.collections.setCurrentIndex(index)
            self.collections.blockSignals(False)
        except Exception as exc:
            self.details.setText(f"Could not load collections: {exc}")

    def _create_collection(self) -> None:
        from reawarp.library.store import SampleLibrary

        name, accepted = QInputDialog.getText(
            self, "New collection", "Collection name:"
        )
        if not accepted or not name.strip():
            return
        try:
            with SampleLibrary() as library:
                library.create_collection(name.strip())
            self._refresh_collections()
            index = self.collections.findData(name.strip())
            if index >= 0:
                self.collections.setCurrentIndex(index)
            self.details.setText(f"Created collection: {name.strip()}")
        except Exception as exc:
            self.details.setText(f"Could not create collection: {exc}")

    def _add_to_collection(self) -> None:
        from reawarp.library.store import SampleLibrary

        asset_id = self.results.currentData()
        collection = self.collections.currentData()
        if not asset_id or not collection:
            self.details.setText("Select an asset and a collection first.")
            return
        try:
            with SampleLibrary() as library:
                added = library.add_to_collection(
                    str(collection), [str(asset_id)])
            self.details.setText(
                f"Added selected asset to {collection}."
                if added
                else f"Selected asset is already in {collection}."
            )
            self._refresh_collections()
        except Exception as exc:
            self.details.setText(f"Could not update collection: {exc}")

    def _show_collection(self) -> None:
        from reawarp.library.store import SampleLibrary

        collection = self.collections.currentData()
        if not collection:
            self.details.setText("Create or select a collection first.")
            return
        try:
            with SampleLibrary() as library:
                assets = library.collection_assets(str(collection))
            self._populate_results(assets, f"asset(s) in {collection}")
        except Exception as exc:
            self.details.setText(f"Could not open collection: {exc}")

    def _archive_evidence_text(self, asset_id: str) -> str:
        """Render authored and computed archive records without merging their roles."""
        from reawarp.library.store import SampleLibrary

        lines: list[str] = []
        with SampleLibrary() as library:
            annotations = library.list_material_annotations(asset_id)
            human = [item for item in annotations if item.author_type == "human"]
            machine = [item for item in annotations if item.author_type == "machine"]
            lines.append(f"HUMAN ANNOTATIONS · {len(human)}")
            for item in human:
                value = json.dumps(item.value, ensure_ascii=False, sort_keys=True)
                author = f" · {item.author}" if item.author else ""
                lines.append(f"  [{item.namespace}{author}] {value}")
            lines.append(f"MACHINE ANNOTATIONS · {len(machine)}")
            for item in machine:
                value = json.dumps(item.value, ensure_ascii=False, sort_keys=True)
                lines.append(f"  [{item.namespace}] {value}")

            relationships = library.list_material_relationships(asset_id)
            lines.append(f"MATERIAL RELATIONSHIPS · {len(relationships)}")
            for link in relationships:
                source = library.get_asset(link["source_asset_id"])
                target = library.get_asset(link["target_asset_id"])
                source_name = source.file_name if source else link["source_asset_id"]
                target_name = target.file_name if target else link["target_asset_id"]
                evidence = json.dumps(
                    link["evidence"], ensure_ascii=False, sort_keys=True
                )
                lines.append(
                    f"  {source_name} --{link['relation_type']}--> {target_name} "
                    f"· {evidence}"
                )
        return "\n".join(lines)

    def _add_human_annotation(self) -> None:
        """Append a human-authored curatorial note to the selected library asset."""
        asset_id = self.results.currentData()
        if not asset_id or self._result_source != "library":
            self.details.setText("Select an indexed library material before annotating.")
            return
        note, accepted = QInputDialog.getMultiLineText(
            self,
            "Add human material note",
            "Curatorial note · this interpretation remains separate from machine analysis:",
        )
        if not accepted or not note.strip():
            return
        from reawarp.library.store import SampleLibrary

        try:
            with SampleLibrary() as library:
                library.add_material_annotation(
                    str(asset_id),
                    author_type="human",
                    namespace="curatorial_note",
                    value=note.strip(),
                )
            self.details.setText("HUMAN NOTE ADDED · original audio and analysis unchanged.")
            self._preview_selected()
        except Exception as exc:
            self.details.setText(f"Could not annotate material: {exc}")

    def _preview_selected(self, *_args: Any) -> None:
        asset_id = self.results.currentData()
        self.annotate_button.setEnabled(
            bool(asset_id) and self._result_source == "library"
        )
        if not asset_id:
            self.evidence_panel.clear()
            return
        if self._result_source == "bundled":
            asset = self._bundled_assets.get(str(asset_id))
            if asset is None:
                return
            detail = (
                f"BUNDLED SAMPLE · {asset.relative_path}\n"
                f"Role {asset.role} · source file is read-only"
            )
            self.details.setText(detail)
            self.evidence_panel.setPlainText(
                "BUNDLED CATALOG ENTRY · role and path are catalog metadata. "
                "No descriptor comparison has been run for this browser-only entry."
            )
            try:
                self.preview.set_audio(read_sample(asset.path, 48_000), 48_000)
            except Exception as exc:
                self.details.setText(detail + f"\nPreview failed: {exc}")
            return

        if self._result_source == "iro":
            asset = self._iro_assets.get(str(asset_id))
            if asset is None:
                return
            meta = asset.metadata or {}
            detail = (
                f"IRO · {asset.pack} · {asset.relative_path}\n"
                f"Role {asset.role} · family {asset.family} · articulation {asset.articulation or '—'}\n"
                f"Release seed {meta.get('seed', asset.seed) or 'n/a'} · "
                f"source feature {asset.source_feature_index if asset.source_feature_index is not None else 'n/a'}"
            )
            identity = str(meta.get("sonic_identity", ""))
            approach = str(meta.get("synthesis_approach", ""))
            equation = str(meta.get("equation", ""))
            if identity:
                detail += f"\nSONIC IDENTITY: {identity}"
            if approach:
                detail += f"\nSYNTHESIS: {approach}"
            if equation:
                detail += f"\nEQUATION: {equation}"
            if not asset.available:
                self.details.setText(
                    detail + f"\nWAV MISSING: {asset.relative_path}")
                self.evidence_panel.setPlainText(
                    "IRO MANIFEST METADATA ONLY · source audio is missing, so "
                    "no audio descriptors or similarity comparison are available."
                )
                self.preview.set_audio(None)
                return
            self.details.setText(detail)
            self.evidence_panel.setPlainText(
                "IRO MANIFEST METADATA · pack, family and articulation describe "
                "the source manifest, not measured similarity or artistic quality."
            )
            try:
                self.preview.set_audio(read_sample(asset.path, 48_000), 48_000)
            except Exception as exc:
                self.details.setText(detail + f"\nIRO preview failed: {exc}")
            return

        from reawarp.library.store import SampleLibrary

        try:
            asset = self._library_results.get(str(asset_id))
            if asset is None:
                with SampleLibrary() as library:
                    asset = library.get_asset(str(asset_id))
            if asset is None:
                self.evidence_panel.setPlainText(
                    "The indexed asset is no longer available in the library database."
                )
                return
            detail_lines = [
                f"{asset.file_name} · {asset.asset_type}",
                f"{asset.duration_seconds:.2f}s · "
                f"{asset.analysis_sample_rate} Hz analysis sample rate",
            ]
            self.details.setText("\n".join(detail_lines))
            evidence = self._asset_evidence_text(asset)
            try:
                archive = self._archive_evidence_text(str(asset_id))
            except Exception as exc:
                archive = f"ARCHIVE RECORDS · unavailable: {exc}"
            self.evidence_panel.setPlainText(
                evidence + ("\n\n" if evidence else "") + archive
            )
            self.preview.set_audio(
                read_sample(asset.path, asset.analysis_sample_rate),
                asset.analysis_sample_rate,
            )
        except Exception as exc:
            self.evidence_panel.setPlainText(
                "Descriptor evidence could not be loaded for this asset."
            )
            self.details.setText(f"Preview failed: {exc}")
