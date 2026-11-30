"""Research Studio widget for CELLNEXUS.

Project management: create / save / load projects, record inputs and
analyses, and generate structured Markdown reports. PySide6 is guarded:
importing this module without PySide6 installed succeeds, but
instantiating the widget raises a clear error.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

try:
    from PySide6.QtWidgets import (
        QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
        QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton,
        QComboBox, QTextEdit, QVBoxLayout, QWidget,
    )
    _QT_AVAILABLE = True
except ImportError:  # PySide6 not installed -- guarded import
    _QT_AVAILABLE = False
    QWidget = object  # type: ignore[assignment]

try:
    from core.projects import (
        Project, generate_report, list_projects, load_project, save_project,
    )
except ImportError:  # allow running as a loose module file
    _ROOT = Path(__file__).resolve().parents[2]
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from core.projects import (  # noqa: E402
        Project, generate_report, list_projects, load_project, save_project,
    )

__all__ = ["ResearchStudioWidget", "default_projects_dir", "default_exports_dir"]


def default_projects_dir() -> Path:
    env = os.environ.get("CELLNEXUS_PROJECTS_DIR")
    if env:
        return Path(env).expanduser()
    return Path(__file__).resolve().parents[2] / "data" / "projects"


def default_exports_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "exports"


_MODULES = ["Image Lab", "Genomic Lab", "Mathematical Lab",
            "Technique Library", "Research Studio"]
_DATA_ORIGINS = ["experimental", "synthetic", "unspecified"]


class ResearchStudioWidget(QWidget):
    """No-arg widget: create/save/load projects and record analyses."""

    def __init__(self, projects_dir=None, parent=None):
        if not _QT_AVAILABLE:
            raise RuntimeError(
                "PySide6 is required for the CELLNEXUS GUI. "
                "Install it with: pip install PySide6")
        super().__init__(parent)
        self.projects_dir = Path(projects_dir) if projects_dir else default_projects_dir()
        self.exports_dir = default_exports_dir()
        self.current_project = None
        self._build_ui()
        self.refresh_list()

    # -- UI ------------------------------------------------------------
    def _build_ui(self):
        layout = QHBoxLayout(self)

        # Left: project list
        left = QVBoxLayout()
        left.addWidget(QLabel("Projects"))
        self.project_list = QListWidget()
        self.project_list.itemClicked.connect(self._on_select)
        left.addWidget(self.project_list)
        self.empty_label = QLabel(
            "No projects yet — create one below to get started.")
        left.addWidget(self.empty_label)
        layout.addLayout(left, 1)

        # Right: create / details / analysis form
        right = QVBoxLayout()
        right.addWidget(QLabel("Create Project"))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Project name")
        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText("Description (optional)")
        right.addWidget(self.name_edit)
        right.addWidget(self.desc_edit)

        btn_row = QHBoxLayout()
        self.create_btn = QPushButton("Create Project")
        self.create_btn.clicked.connect(self._create_project)
        self.save_btn = QPushButton("Save Project")
        self.save_btn.clicked.connect(self._save_project)
        self.load_btn = QPushButton("Load Project…")
        self.load_btn.clicked.connect(self._load_project_dialog)
        btn_row.addWidget(self.create_btn)
        btn_row.addWidget(self.save_btn)
        btn_row.addWidget(self.load_btn)
        right.addLayout(btn_row)

        right.addWidget(QLabel("Selected Project"))
        self.details = QTextEdit()
        self.details.setReadOnly(True)
        self.details.setPlaceholderText("No project selected.")
        right.addWidget(self.details)

        right.addWidget(QLabel("Add Input"))
        input_row = QHBoxLayout()
        self.input_kind = QComboBox()
        self.input_kind.addItems(["image", "expression matrix", "csv", "other"])
        self.add_input_btn = QPushButton("Add Input File…")
        self.add_input_btn.clicked.connect(self._add_input)
        input_row.addWidget(self.input_kind)
        input_row.addWidget(self.add_input_btn)
        right.addLayout(input_row)

        right.addWidget(QLabel("Add Analysis Record"))
        self.module_combo = QComboBox()
        self.module_combo.addItems(_MODULES)
        right.addWidget(self.module_combo)
        self.method_edit = QLineEdit()
        self.method_edit.setPlaceholderText("Method (e.g. Otsu thresholding)")
        right.addWidget(self.method_edit)
        self.origin_combo = QComboBox()
        self.origin_combo.addItems(_DATA_ORIGINS)
        right.addWidget(self.origin_combo)
        self.params_edit = QPlainTextEdit()
        self.params_edit.setPlaceholderText('Parameters as JSON, e.g. {"threshold": 128}')
        right.addWidget(self.params_edit)
        self.results_edit = QPlainTextEdit()
        self.results_edit.setPlaceholderText('Results summary as JSON, e.g. {"cell_count": 42}')
        right.addWidget(self.results_edit)
        self.add_analysis_btn = QPushButton("Add Analysis")
        self.add_analysis_btn.clicked.connect(self._add_analysis)
        right.addWidget(self.add_analysis_btn)

        report_row = QHBoxLayout()
        self.report_btn = QPushButton("Generate Report")
        self.report_btn.clicked.connect(self._generate_report)
        self.export_btn = QPushButton("Export Project…")
        self.export_btn.clicked.connect(self._export_project)
        report_row.addWidget(self.report_btn)
        report_row.addWidget(self.export_btn)
        right.addLayout(report_row)

        layout.addLayout(right, 2)

    # -- helpers ---------------------------------------------------------
    def _safe_filename(self, name: str) -> str:
        return "".join(c if c.isalnum() or c in "-_ " else "_" for c in name).strip().replace(" ", "_") or "project"

    def _project_path(self, project: Project) -> Path:
        return self.projects_dir / f"{self._safe_filename(project.name)}.json"

    def _parse_json_field(self, text: str, label: str) -> dict:
        text = text.strip()
        if not text:
            return {}
        try:
            value = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {label}: {exc}") from exc
        if not isinstance(value, dict):
            raise ValueError(f"{label} must be a JSON object.")
        return value

    def refresh_list(self):
        self.project_list.clear()
        projects = list_projects(self.projects_dir)
        self.empty_label.setVisible(not projects)
        for name, path, updated in projects:
            item = QListWidgetItem(f"{name}  ({updated})")
            item.setData(32, path)  # Qt.UserRole
            self.project_list.addItem(item)

    def _show_details(self):
        if self.current_project is None:
            self.details.setPlainText("No project selected.")
            return
        p = self.current_project
        lines = [f"Name: {p.name}", f"Description: {p.description or '(none)'}",
                 f"Created: {p.created_at}", f"Updated: {p.updated_at}",
                 f"Inputs: {len(p.inputs)}", f"Analyses: {len(p.analyses)}", ""]
        for inp in p.inputs:
            lines.append(f"Input: {inp.get('path')} [{inp.get('kind')}] "
                         f"origin={inp.get('data_origin')}")
        for a in p.analyses:
            lines.append(f"Analysis: {a.get('module')} — {a.get('method')} "
                         f"origin={a.get('data_origin')}")
        if p.notes:
            lines.append(f"Notes: {p.notes}")
        self.details.setPlainText("\n".join(lines))

    # -- actions ---------------------------------------------------------
    def _create_project(self):
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing name", "Enter a project name first.")
            return
        try:
            self.current_project = Project(name=name, description=self.desc_edit.text().strip())
            save_project(self.current_project, self._project_path(self.current_project))
        except ValueError as exc:
            QMessageBox.warning(self, "Cannot create project", str(exc))
            return
        self.refresh_list()
        self._show_details()
        QMessageBox.information(self, "Project created", f"Project '{name}' created.")

    def _save_project(self):
        if self.current_project is None:
            QMessageBox.warning(self, "No project", "Create or load a project first.")
            return
        try:
            path = save_project(self.current_project, self._project_path(self.current_project))
        except ValueError as exc:
            QMessageBox.warning(self, "Cannot save project", str(exc))
            return
        self.refresh_list()
        self._show_details()
        QMessageBox.information(self, "Saved", f"Saved to {path}")

    def _load_project_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load Project", str(self.projects_dir), "Project JSON (*.json)")
        if path:
            self.load_project_file(path)

    def load_project_file(self, path):
        try:
            self.current_project = load_project(path)
        except ValueError as exc:
            QMessageBox.warning(self, "Cannot load project", str(exc))
            return
        self.name_edit.setText(self.current_project.name)
        self.desc_edit.setText(self.current_project.description)
        self._show_details()

    def _on_select(self, item):
        path = item.data(32)
        if path:
            self.load_project_file(path)

    def _add_input(self):
        if self.current_project is None:
            QMessageBox.warning(self, "No project", "Create or load a project first.")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Select Input File", str(Path.home()))
        if not path:
            return
        self.current_project.add_input(
            path, kind=self.input_kind.currentText(),
            data_origin=self.origin_combo.currentText())
        save_project(self.current_project, self._project_path(self.current_project))
        self._show_details()

    def _add_analysis(self):
        if self.current_project is None:
            QMessageBox.warning(self, "No project", "Create or load a project first.")
            return
        try:
            params = self._parse_json_field(self.params_edit.toPlainText(), "Parameters")
            results = self._parse_json_field(self.results_edit.toPlainText(), "Results summary")
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid JSON", str(exc))
            return
        self.current_project.add_analysis(
            module=self.module_combo.currentText(),
            method=self.method_edit.text().strip() or "(unspecified)",
            parameters=params, results_summary=results,
            data_origin=self.origin_combo.currentText())
        save_project(self.current_project, self._project_path(self.current_project))
        self.method_edit.clear()
        self.params_edit.clear()
        self.results_edit.clear()
        self._show_details()
        QMessageBox.information(self, "Analysis added", "Analysis record added and project saved.")

    def _generate_report(self):
        if self.current_project is None:
            QMessageBox.warning(self, "No project", "Create or load a project first.")
            return
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        out = self.exports_dir / f"{self._safe_filename(self.current_project.name)}_report.md"
        try:
            path = generate_report(self.current_project, out)
        except Exception as exc:  # noqa: BLE001 - surface to user
            QMessageBox.warning(self, "Report failed", str(exc))
            return
        QMessageBox.information(self, "Report generated", f"Report saved to {path}")

    def _export_project(self):
        if self.current_project is None:
            QMessageBox.warning(self, "No project", "Create or load a project first.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Project", str(self.exports_dir / f"{self._safe_filename(self.current_project.name)}.json"),
            "Project JSON (*.json)")
        if not path:
            return
        try:
            save_project(self.current_project, path)
        except ValueError as exc:
            QMessageBox.warning(self, "Export failed", str(exc))
            return
        QMessageBox.information(self, "Exported", f"Project exported to {path}")
